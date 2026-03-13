#Luego de tener la maquina con minikube

minikube start --cpus=4 --memory=8192

kubectl get nodes
kubectl get pods -A


Instalar Kubeflow Pipelines standalone

La guía oficial indica exportar PIPELINE_VERSION, aplicar cluster-scoped-resources, esperar la CRD y luego desplegar el entorno. En Minikube

Definir versión
export PIPELINE_VERSION=2.15.0
echo $PIPELINE_VERSION

Instalar recursos globales
kubectl apply -k "github.com/kubeflow/pipelines/manifests/kustomize/cluster-scoped-resources?ref=$PIPELINE_VERSION"

Esperar la CRD
kubectl wait --for condition=established --timeout=60s crd/applications.app.k8s.io

Instalar Kubeflow Pipelines en modo platform-agnostic
kubectl apply -k "github.com/kubeflow/pipelines/manifests/kustomize/env/platform-agnostic?ref=$PIPELINE_VERSION"

Verificar avance
kubectl get pods -n kubeflow

actualizando en vivo:
kubectl get pods -n kubeflow -w

Debemos esperar hasta que los pods principales estén en Running o Completed. Si alguno queda en Pending, normalmente es por recursos. Si alguno cae en CrashLoopBackOff, revisa describe y logs.

Comandos útiles de validación
kubectl get pods -n kubeflow
kubectl get svc -n kubeflow
kubectl get pvc -n kubeflow

Estos te muestran:
pods: procesos/contenedores ejecutándose
services: servicios internos del clúster
pvc: almacenamiento persistente usado por KFP

Abrir la UI de Kubeflow
Cuando todo esté arriba, abre la UI con port-forward:
kubectl port-forward --address 0.0.0.0 -n kubeflow svc/ml-pipeline-ui 8080:80

En Nuestro caso con la maquina que hemos venido trabajando 
http://192.168.100.3:8080

Para subir nuestro pipeline ML
Instalar Python, pip y entorno virtual

Dentro de Ubuntu:
sudo apt update
sudo apt install -y python3-pip python3-venv

Crea una carpeta de trabajo para el pipeline:
mkdir -p ~/kfp-iris
cd ~/kfp-iris

Crea y activa un entorno virtual:
python3 -m venv .venv
source .venv/bin/activate

Instala el SDK de Kubeflow Pipelines:
python -m pip install --upgrade pip
python -m pip install kfp

La documentación actual indica compilar el pipeline a YAML con el KFP SDK compiler antes de subirlo.

Crear el archivo iris_pipeline.py


Dentro de:
cd ~/kfp-iris
crea:

nano iris_pipeline.py

Compilar el pipeline a YAML
Con el entorno virtual activo:

python iris_pipeline.py

La documentación oficial indica que para ejecutar un pipeline primero debes compilarlo a IR YAML.

Verifica que se creó:

ls -lh

Debes ver:

iris_pipeline.py
iris_pipeline.yaml

Como nuestra carpeta compartida por defecto es /vagrant, copiamos así:

cp ~/kfp-iris/iris_pipeline.yaml /vagrant/

Verifica:
ls /vagrant

Desde Windows, el archivo aparecerá en la misma carpeta donde tenemos el Vagrantfile.

Subir el pipeline a la UI de Kubeflow
La forma oficial en la UI es:
ir a Pipelines
hacer clic en Upload pipeline

subir el archivo .yaml
crear el pipeline
ir a Runs

crear una ejecución.

En la UI
abre http://192.168.100.3:8080
entra a Pipelines

clic en Upload pipeline
selecciona iris_pipeline.yaml
nombre sugerido:
Iris ML Pipeline
descripción sugerida:
Pipeline de clasificación con Iris y RandomForest
clic en Create

Ejecutar la prueba con Iris
Crear el Run

Ve a:

Runs
Create run
Completa así:
Experiment: iris-exp
Run name: iris-run-1
Parámetros:
test_size = 0.2
random_state = 42
n_estimators = 100
Luego clic en Start. La documentación oficial indica justamente ese flujo en la dashboard: compilar YAML, subir pipeline, crear run y arrancarlo.

Verificar que la prueba corre bien
En la UI debes ver el grafo:
load-split-data
train-model
evaluate-model
El resultado correcto es:

load-split-data ✅

train-model ✅

evaluate-model ✅

Ver los logs del resultado
Haz clic en evaluate-model y luego en Logs.
Debes ver algo parecido a:
Accuracy: 0.9000
Classification report:
...

Eso ya es la prueba final con Iris.

Verificación adicional por terminal

Mientras corre o después, puedes mostrar en Ubuntu:

kubectl get pods -n kubeflow | grep iris

Eso evidencia que Kubeflow ejecutó el pipeline como recursos del clúster.

También puedes revisar todo el namespace:

kubectl get pods -n kubeflow

Qué hacer si volvemos a apagar la VM

vagrant halt

luego normalmente basta con:

vagrant up
vagrant ssh servidorUbuntu
minikube start
kubectl get nodes
kubectl get pods -n kubeflow

Esperar que todos esten en runing

kubectl port-forward --address 0.0.0.0 -n kubeflow svc/ml-pipeline-ui 8080:80
Mientras no hagas minikube delete, el clúster suele conservarse.