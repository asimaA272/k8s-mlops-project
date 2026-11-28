# K8s MLOps Project (Iris)

Workflow: Terraform -> Minikube (2 nodes) -> Kubeflow Pipelines 2.15.0 -> Jenkins
-> MLflow Model Registry -> MLflow serving (3 replicas) -> NGINX Ingress

## Folders
- terraform/ : minikube cluster (null_resource) aur namespaces (Kubernetes provider)
- scripts/   : Kubeflow install aur project verification
- ml/        : preprocess, train, evaluate, package; KFP pipeline
- k8s/       : MLflow server aur storage (PVC)
- serving/   : Deployment, Service, Ingress
- jenkins/   : Jenkinsfile aur run.sh (Windows Jenkins se WSL)
- evidence/  : verification output

## Chalane ka tareeqa
1. `cd terraform && terraform init && terraform plan && terraform apply`
2. `bash scripts/install_kubeflow.sh` (kubectl apply -k)
3. `kubectl apply -f k8s/mlflow.yaml`
4. `docker build -t iris-ml:1.0 ml` phir `minikube -p mlops image load iris-ml:1.0`
5. Jenkins job (Pipeline from SCM, `jenkins/Jenkinsfile`): build, pipeline run, deploy
6. `python3 scripts/verify_all.py`

## Troubleshooting
Multi-node minikube par MySQL/SeaweedFS ko "permission denied" aaya tha. Un ke
hostPath folders (/tmp/hostpath-provisioner/kubeflow/) par node ke andar chmod
karke pods dobara banaye. Yeh sirf local lab ke liye hai.

Video link:
