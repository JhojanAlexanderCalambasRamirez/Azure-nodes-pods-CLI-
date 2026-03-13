# MicroProyecto 2 - Computacion en la Nube
## Kubernetes en Azure (AKS)

### Integrantes
- Oscar Portela - 22507314
- Angelo Parra - 22506988
- Alexander Calambas - 22602907

---

## HERRAMIENTAS NECESARIAS

| Herramienta | Donde se usa | Notas |
|-------------|--------------|-------|
| Azure Portal | Navegador | Crear cluster, ver metricas |
| Azure Cloud Shell | Dentro del portal (icono `>_`) | kubectl, az CLI — cambiar a **Bash** (no PowerShell) |
| Docker Desktop | Mac local | Construir y subir imagenes al ACR |
| Terminal Mac | Mac local | Comandos docker build/push |

> **IMPORTANTE**: El Cloud Shell por defecto abre en PowerShell. Cambiarlo a **Bash** desde el menu desplegable en la barra superior del Cloud Shell antes de ejecutar cualquier comando.

---

## CONFIGURACION DEL CLUSTER AKS

### Datos del cluster creado en Azure Portal

| Campo | Valor |
|-------|-------|
| Subscription | Azure for Students |
| Resource group | rg-microproyecto2 |
| Cluster name | aks-microproyecto2 |
| Region | **Central US** |
| Kubernetes version | 1.33.6 |
| Node size | **Standard_D2s_v3** (2 vCPUs, 8 GiB) |
| Node count | 2 |
| Scale method | **Manual** |
| Availability zones | **None** |
| Pricing tier | Free |
| Network config | Azure CNI Overlay |
| DNS prefix | aks-microproyecto2-dns |
| Identity | System-assigned managed identity |
| Auth | Local accounts with Kubernetes RBAC |

### Por que esta configuracion (problemas encontrados)

- **East US bloqueado**: La suscripcion de estudiante no permite `Standard_DS2_v2` en East US
- **West US 2 bloqueado**: La politica de la suscripcion bloquea ese region completamente
- **Central US funciona**: `Standard_D2s_v3` si esta en la lista de VMs permitidas
- **Availability zones = None**: La zona 1 no esta soportada en la suscripcion de estudiante
- **Scale method = Manual, 2 nodos**: El autoscaling supera el limite de vCPUs (quota DSv3: 4 vCPUs = 2 nodos x 2 vCPUs)

### Verificar regiones y VMs disponibles (Cloud Shell - Bash)

```bash
# Ver regiones disponibles
az account list-locations -o table

# Ver quota de vCPUs en una region
az vm list-usage --location centralus --output table | grep -v "0 / 0"

# Ver VMs permitidas para AKS en una region (si falla el deploy, el error lista las permitidas)
az aks get-versions --location centralus --output table
```

---

## PUNTO 1: Cluster AKS

### Paso 1 — Conectar kubectl al cluster (Cloud Shell - Bash)

```bash
az aks get-credentials --resource-group rg-microproyecto2 --name aks-microproyecto2
```

### Paso 2 — Verificar los nodos

```bash
# Ver nodos (deben estar en estado Ready)
kubectl get nodes

# Ver nodos con detalle (IP, OS, version)
kubectl get nodes -o wide

# Ver todos los pods del sistema
kubectl get pods --all-namespaces
```

Resultado esperado:
```
NAME                                STATUS   ROLES    AGE   VERSION
aks-agentpool-30421801-vmss000000   Ready    <none>   Xm    v1.33.6
aks-agentpool-30421801-vmss000001   Ready    <none>   Xm    v1.33.6
```

### Paso 3 — Verificar con Azure CLI

```bash
# Ver el cluster en la suscripcion
az aks list --output table

# Ver estado detallado
az aks show --resource-group rg-microproyecto2 --name aks-microproyecto2 --output table

# Ver node pools
az aks nodepool list --resource-group rg-microproyecto2 --cluster-name aks-microproyecto2 --output table
```

---

## PUNTO 2: Aplicacion de Clasificacion de Imagenes

### Contexto

La imagen original del tutorial (`kubermatic/dl-model:latest`) ya no existe en Docker Hub (articulo del 2020). Se construyo una imagen propia usando PyTorch + Flask y se subio a Azure Container Registry (ACR).

### Paso 1 — Crear Azure Container Registry (Cloud Shell - Bash)

```bash
# Registrar el proveedor si no esta registrado
az provider register --namespace Microsoft.ContainerRegistry

# Crear el ACR (tier Basic = gratis para estudiantes)
az acr create --resource-group rg-microproyecto2 --name acrmp2jhojan --sku Basic

# Habilitar acceso con usuario/contrasena
az acr update --name acrmp2jhojan --admin-enabled true

# Ver las credenciales
az acr credential show --name acrmp2jhojan --output table
```

### Paso 2 — Crear la app (Mac - Terminal local)

```bash
mkdir ~/dl-app && cd ~/dl-app
```

Crear `app.py`:

```python
from flask import Flask, request, jsonify
from torchvision import models, transforms
from PIL import Image
import torch
import io

app = Flask(__name__)
model = models.resnet18(pretrained=True)
model.eval()

LABELS = ["tench","goldfish","shark","frog","cat","dog","horse","elephant","bear","zebra"]

transform = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize([0.485,0.456,0.406],[0.229,0.224,0.225])
])

@app.route('/predict', methods=['POST'])
def predict():
    file = request.files['img']
    img = Image.open(io.BytesIO(file.read())).convert('RGB')
    t = transform(img).unsqueeze(0)
    with torch.no_grad():
        out = model(t)
    idx = torch.argmax(out, 1).item()
    return jsonify(prediction=LABELS[idx % len(LABELS)])

@app.route('/')
def health():
    return jsonify(status='ok')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
```

Crear `Dockerfile`:

```dockerfile
FROM python:3.9-slim
WORKDIR /app
RUN pip install flask torch torchvision pillow --no-cache-dir
COPY app.py .
CMD ["python", "app.py"]
```

### Paso 3 — Construir y subir la imagen (Mac - Terminal local)

> **IMPORTANTE**: Usar `--platform linux/amd64` porque los nodos AKS son amd64.
> Si se construye sin este flag en un Mac Apple Silicon (M1/M2), genera imagen arm64 que no funciona en AKS.

```bash
# Login al ACR (usuario: acrmp2jhojan, contrasena: la del paso anterior)
docker login acrmp2jhojan.azurecr.io

# Construir para amd64 Y subir directamente al ACR en un solo comando
docker buildx build --platform linux/amd64 \
  -t acrmp2jhojan.azurecr.io/dl-model:latest \
  --push ~/dl-app
```

Este comando tarda ~7 minutos (descarga capas base para amd64 + instala torch).

### Paso 4 — Vincular ACR al AKS (Cloud Shell - Bash)

```bash
az aks update \
  --name aks-microproyecto2 \
  --resource-group rg-microproyecto2 \
  --attach-acr acrmp2jhojan
```

### Paso 5 — Desplegar en AKS (Cloud Shell - Bash)

```bash
cat > dl-deployment.yaml << 'EOF'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kubermatic-dl-deployment
spec:
  replicas: 1
  selector:
    matchLabels:
      app: kubermatic-dl
  template:
    metadata:
      labels:
        app: kubermatic-dl
    spec:
      containers:
      - name: kubermatic-dl
        image: acrmp2jhojan.azurecr.io/dl-model:latest
        ports:
        - containerPort: 5000
---
apiVersion: v1
kind: Service
metadata:
  name: kubermatic-dl-deployment
spec:
  selector:
    app: kubermatic-dl
  ports:
  - protocol: TCP
    port: 80
    targetPort: 5000
  type: LoadBalancer
EOF

kubectl apply -f dl-deployment.yaml

# Ver que el pod arranque (puede tardar 2-3 min en descargar la imagen)
kubectl get pods --watch
```

### Paso 6 — Probar la aplicacion (Cloud Shell - Bash)

```bash
# Obtener IP publica del servicio
kubectl get service kubermatic-dl-deployment

# Descargar imagen de prueba
curl -L -o dog.jpg "https://upload.wikimedia.org/wikipedia/commons/2/26/YellowLabradorLooking_new.jpg"

# Hacer prediccion (reemplazar IP)
curl -X POST -F img=@dog.jpg http://172.169.85.45/predict
```

Respuesta esperada:
```json
{"prediction":"bear"}
```

---

## PUNTO 3: Aplicacion de Interes

Despliegue de servidor web **nginx** con 2 replicas.

### Paso 1 — Crear el archivo (Cloud Shell - Bash)

```bash
cat > app-propia.yaml << 'EOF'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: mi-aplicacion
spec:
  replicas: 2
  selector:
    matchLabels:
      app: mi-aplicacion
  template:
    metadata:
      labels:
        app: mi-aplicacion
    spec:
      containers:
      - name: mi-aplicacion
        image: nginx:latest
        ports:
        - containerPort: 80
---
apiVersion: v1
kind: Service
metadata:
  name: mi-aplicacion-service
spec:
  selector:
    app: mi-aplicacion
  ports:
  - protocol: TCP
    port: 80
    targetPort: 80
  type: LoadBalancer
EOF
```

### Paso 2 — Desplegar y verificar

```bash
kubectl apply -f app-propia.yaml

# Ver que los 2 pods arranquen
kubectl get pods --watch

# Obtener IP publica
kubectl get service mi-aplicacion-service --watch
```

### Paso 3 — Probar

```bash
# Probar con curl
curl http://<EXTERNAL-IP>

# O abrir en el navegador: http://<EXTERNAL-IP>
```

Debe mostrar la pagina de bienvenida de nginx.

---

## PUNTO 4: Supervision y Monitoreo

### Desde el portal de Azure

1. Ir a: **Home > aks-microproyecto2**
2. En el menu izquierdo: **Monitoring > Insights** — ver CPU y memoria por nodo
3. En el menu izquierdo: **Monitoring > Metrics** — crear graficas personalizadas
4. En el menu izquierdo: **Workloads** — ver todos los deployments y pods

### Desde kubectl (Cloud Shell - Bash)

```bash
# Ver uso de CPU y memoria por nodo
kubectl top nodes

# Ver uso de CPU y memoria por pod
kubectl top pods

# Ver uso en todos los namespaces
kubectl top pods --all-namespaces

# Ver eventos recientes del cluster
kubectl get events --sort-by='.lastTimestamp'

# Ver logs de un pod especifico
kubectl logs <nombre-pod>

# Ver logs en tiempo real
kubectl logs -f <nombre-pod>

# Descripcion completa de un nodo
kubectl describe node aks-agentpool-30421801-vmss000000
```

### Ver estado general del cluster

```bash
# Ver todos los recursos desplegados
kubectl get all

# Ver deployments
kubectl get deployments

# Ver servicios con IPs
kubectl get services
```

---

## PUNTO EXTRA: Horizontal Autoscaling (en Minikube, no en AKS)

Se ejecuta en el Mac local usando Minikube. No usar AKS para esto — consume creditos de Azure.

### Paso 1 — Instalar Minikube (Mac local)

```bash
brew install minikube
```

### Paso 2 — Iniciar Minikube

```bash
minikube start
```

Minikube usa Docker Desktop como driver. Asegurarse de que Docker Desktop este corriendo antes.

### Paso 3 — Habilitar metrics-server

El HPA necesita el metrics-server para medir el CPU de los pods.

```bash
minikube addons enable metrics-server
```

### Paso 4 — Crear el deployment con resources definidos

IMPORTANTE: El deployment debe tener `resources.requests.cpu` definido, de lo contrario
el HPA muestra `<unknown>` y no funciona.

```bash
# Crear el deployment
kubectl create deployment php-apache --image=registry.k8s.io/hpa-example

# Agregar resource requests de CPU (necesario para HPA)
kubectl patch deployment php-apache --patch '{"spec":{"template":{"spec":{"containers":[{"name":"hpa-example","resources":{"requests":{"cpu":"200m"}}}]}}}}'

# Exponer el deployment internamente
kubectl expose deployment php-apache --port=80
```

### Paso 5 — Crear el HPA

```bash
# Escala entre 1 y 10 pods cuando el CPU supere el 50%
kubectl autoscale deployment php-apache --cpu-percent=50 --min=1 --max=10
```

### Paso 6 — Verificar que el HPA este midiendo CPU

```bash
kubectl get hpa --watch
```

Esperar hasta que la columna TARGETS muestre un valor real (ej: `0%/50%`).
Si muestra `<unknown>/50%` esperar ~1 minuto.

### Paso 7 — Generar carga (Terminal 2)

Abrir una segunda terminal y ejecutar:

```bash
kubectl run -i --tty load-generator \
  --rm --image=busybox:1.28 \
  --restart=Never -- \
  /bin/sh -c "while sleep 0.01; do wget -q -O- http://php-apache; done"
```

Dejar corriendo. Este comando genera trafico continuo al pod para subir el CPU.

### Paso 8 — Ver el escalado en accion (Terminal 1)

```bash
# Ver como sube el CPU y aumentan las replicas
kubectl get hpa --watch

# Ver los pods creandose
kubectl get pods --watch
```

Resultado esperado — el HPA escala de 1 a varios pods automaticamente:

```
NAME         REFERENCE               TARGETS       MINPODS   MAXPODS   REPLICAS
php-apache   Deployment/php-apache   0%/50%        1         10        1
php-apache   Deployment/php-apache   13%/50%       1         10        1
php-apache   Deployment/php-apache   398%/50%      1         10        4
php-apache   Deployment/php-apache   398%/50%      1         10        8
```

### Paso 9 — Detener la carga y ver como escala hacia abajo

En Terminal 2 presionar `Ctrl+C` para detener el generador de carga.

El HPA reduce los pods de vuelta a 1 automaticamente. Esto tarda ~5 minutos (periodo de cooldown).

```bash
kubectl get hpa --watch
```

### Paso 10 — Limpiar

```bash
kubectl delete deployment php-apache
kubectl delete service php-apache
kubectl delete hpa php-apache
minikube stop
```

---

## RECREAR EL CLUSTER PARA SUSTENTACION

El cluster consume creditos aunque no se use activamente. Seguir este flujo:

### Antes de eliminar — guardar archivos YAML

Los archivos YAML ya estan en el Cloud Shell pero se pierden al cerrar sesion.
Guardarlos localmente o tenerlos en este README para recrearlos.

### Pausar el cluster (ahorra creditos sin eliminar)

```bash
# En Cloud Shell
az aks stop --resource-group rg-microproyecto2 --name aks-microproyecto2

# Reanudar
az aks start --resource-group rg-microproyecto2 --name aks-microproyecto2
```

### Eliminar y recrear para la sustentacion

```bash
# Eliminar todo
az group delete --name rg-microproyecto2 --yes --no-wait
```

Recrear el cluster con la misma configuracion desde Azure Portal (~10 min) y luego:

```bash
# Reconectar kubectl
az aks get-credentials --resource-group rg-microproyecto2 --name aks-microproyecto2

# Vincular ACR (ya existe, no hay que recrearlo)
az aks update --name aks-microproyecto2 --resource-group rg-microproyecto2 --attach-acr acrmp2jhojan

# Redesplegar las apps (los YAML ya estan guardados)
kubectl apply -f dl-deployment.yaml
kubectl apply -f app-propia.yaml
```

---

## NOTAS IMPORTANTES
- Detener el cluster cuando no se use: `az aks stop --resource-group rg-microproyecto2 --name aks-microproyecto2`
- El ACR (`acrmp2jhojan`) no consume creditos significativos — se puede dejar
- Para la sustentacion: recrear el cluster el dia anterior (~10 min de espera)
- La sustentacion es en parejas pero calificada individualmente
- Subir los scripts/YAML al sitio del curso antes de la sustentacion
