#!/usr/bin/env bash
cd ~/k8s-mlops-project
K="kubectl --context mlops"

echo "1. Docker check..."
docker info >/dev/null 2>&1 || { sudo service docker start; sleep 8; }

echo "2. Minikube start (2-5 minute lag sakte hain)..."
minikube start -p mlops

echo "3. Pods ka intezar..."
$K wait --for=condition=Available deploy --all -n ingress-nginx --timeout=600s
$K wait --for=condition=Available deploy --all -n kubeflow --timeout=900s
$K wait --for=condition=Available deploy --all -n mlflow --timeout=600s
$K wait --for=condition=Available deploy --all -n serving --timeout=600s

echo "4. Port-forward start..."
pkill -f "port-forward" 2>/dev/null
nohup $K port-forward -n ingress-nginx svc/ingress-nginx-controller 18090:80 >/dev/null 2>&1 &
nohup $K port-forward -n mlflow svc/mlflow 5000:5000 >/dev/null 2>&1 &
nohup $K port-forward -n kubeflow svc/ml-pipeline-ui 8085:80 >/dev/null 2>&1 &
sleep 6

echo; $K get nodes; $K get pods -n serving -o wide
echo; echo "GUI: http://localhost:8000   MLflow: http://localhost:5000   Kubeflow: http://localhost:8085"
python3 gui.py
