PASOS PARA RECREAR EL CLUSTER AKS - DIA DE SUSTENTACION
Universidad Autonoma de Occidente - Computacion en la Nube - MicroProyecto 2


TIEMPO ESTIMADO TOTAL: 20 minutos


---------------------------------------------------------------
PASO 1 - CREAR EL CLUSTER EN AZURE PORTAL (10 minutos)
---------------------------------------------------------------

Ir a portal.azure.com e iniciar sesion con la cuenta de estudiante.

Buscar "Kubernetes services" en la barra de busqueda y hacer clic en Crear.

Configuracion del cluster:

    Subscription:        Azure for Students
    Resource group:      rg-microproyecto2  (crear nuevo con ese nombre)
    Cluster name:        aks-microproyecto2
    Region:              Central US
    Kubernetes version:  dejar la que aparece por defecto
    Node size:           Standard D2s v3  (buscar en el buscador "D2s v3")
    Node count:          2
    Scale method:        Manual
    Availability zones:  None
    Pricing tier:        Free

Hacer clic en Revisar y crear, luego en Crear.
Esperar hasta que aparezca "Your deployment is complete".
Hacer clic en "Go to resource".


---------------------------------------------------------------
PASO 2 - ABRIR CLOUD SHELL EN BASH (1 minuto)
---------------------------------------------------------------

Hacer clic en el icono de terminal que aparece en la barra superior del portal de Azure.
Si abre en PowerShell, cambiar a Bash desde el menu desplegable en la parte superior del Cloud Shell.


---------------------------------------------------------------
PASO 3 - CONECTAR KUBECTL AL CLUSTER (1 minuto)
---------------------------------------------------------------

Ejecutar en Cloud Shell:

    az aks get-credentials --resource-group rg-microproyecto2 --name aks-microproyecto2

Verificar que los nodos esten listos:

    kubectl get nodes

Debe mostrar 2 nodos en estado Ready. Si no aparecen, esperar un minuto y volver a ejecutar.


---------------------------------------------------------------
PASO 4 - CREAR EL CONTAINER REGISTRY (2 minutos)
---------------------------------------------------------------

Ejecutar estos comandos uno por uno en Cloud Shell:

    az acr create --resource-group rg-microproyecto2 --name acrmp2jhojan --sku Basic

    az acr update --name acrmp2jhojan --admin-enabled true

    az acr credential show --name acrmp2jhojan --output table

El ultimo comando muestra el usuario y la contrasena. Anotar la contrasena (columna PASSWORD).


---------------------------------------------------------------
PASO 5 - SUBIR LA IMAGEN DESDE EL MAC (3 minutos)
---------------------------------------------------------------

Abrir una terminal en el Mac local (no el Cloud Shell).

Ejecutar:

    docker login acrmp2jhojan.azurecr.io

Cuando pida usuario escribir:   acrmp2jhojan
Cuando pida contrasena escribir la del paso anterior.

Luego ejecutar:

    docker push acrmp2jhojan.azurecr.io/dl-model:latest

Esperar hasta que termine el push. Debe mostrar al final "pushed" para cada capa.

NOTA: Si Docker Desktop no esta abierto, abrirlo primero y esperar a que diga "Docker Desktop is running".


---------------------------------------------------------------
PASO 6 - VINCULAR EL REGISTRY AL CLUSTER (2 minutos)
---------------------------------------------------------------

Volver al Cloud Shell y ejecutar:

    az aks update --name aks-microproyecto2 --resource-group rg-microproyecto2 --attach-acr acrmp2jhojan

Esperar hasta que termine. Muestra una barra de progreso.


---------------------------------------------------------------
PASO 7 - CREAR LOS ARCHIVOS YAML (1 minuto)
---------------------------------------------------------------

Ejecutar en Cloud Shell para crear el archivo del clasificador de imagenes:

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

Ejecutar en Cloud Shell para crear el archivo de la app nginx:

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


---------------------------------------------------------------
PASO 8 - DESPLEGAR LAS APLICACIONES (3 minutos)
---------------------------------------------------------------

Ejecutar en Cloud Shell:

    kubectl apply -f dl-deployment.yaml
    kubectl apply -f app-propia.yaml

Ver como arrancan los pods:

    kubectl get pods --watch

Esperar hasta que los 3 pods digan Running. El clasificador puede tardar 2-3 minutos
porque descarga la imagen del registry.

Presionar Ctrl+C para salir del watch cuando todos esten Running.


---------------------------------------------------------------
PASO 9 - VERIFICAR TODO (para la sustentacion)
---------------------------------------------------------------

Ejecutar en Cloud Shell:

    kubectl get nodes

    kubectl get pods

    kubectl get services

    kubectl top nodes

    kubectl top pods

    kubectl get all


---------------------------------------------------------------
PASO 10 - PROBAR LAS APLICACIONES
---------------------------------------------------------------

Ver las IPs publicas de los servicios:

    kubectl get services

Las IPs cambian cada vez que se recrea el cluster. Usar las que aparezcan.

Probar el clasificador de imagenes:

    curl -L -o dog.jpg "https://upload.wikimedia.org/wikipedia/commons/2/26/YellowLabradorLooking_new.jpg"

    curl -X POST -F img=@dog.jpg http://IP-DEL-CLASIFICADOR/predict

Reemplazar IP-DEL-CLASIFICADOR con la IP del servicio kubermatic-dl-deployment.
La respuesta debe ser algo como:  {"prediction":"bear"}

Probar nginx:
Abrir el navegador y escribir la IP del servicio mi-aplicacion-service.
Debe mostrar la pagina de bienvenida de nginx.


---------------------------------------------------------------
RESUMEN DE TIEMPOS
---------------------------------------------------------------

    Crear cluster en portal:      10 minutos
    Crear ACR y credenciales:      2 minutos
    Docker push desde Mac:         3 minutos
    Vincular ACR al cluster:       2 minutos
    Crear YAML y desplegar:        1 minuto
    Pods en Running:               3 minutos
    Total aproximado:             20 minutos


---------------------------------------------------------------
NOTAS IMPORTANTES
---------------------------------------------------------------

- Abrir Docker Desktop en el Mac ANTES de empezar el paso 5.
- El Cloud Shell debe estar en Bash, no en PowerShell.
- Las IPs publicas de los servicios cambian cada vez que se recrea el cluster.
- El ACR se llama acrmp2jhojan y debe crearse en el mismo resource group.
- Si el clasificador tarda en arrancar, es normal. Esperar hasta que diga Running.
- Para verificar el monitoreo en el portal: ir a aks-microproyecto2, menu izquierdo, Monitoring, Insights.
