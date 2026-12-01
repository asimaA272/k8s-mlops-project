#!/usr/bin/env bash
cd ~/k8s-mlops-project
K="kubectl --context mlops"

echo "1. Dono nodes Ready hone ka intezar..."
for i in $(seq 1 60); do
  n=$($K get nodes --no-headers 2>/dev/null | grep -c " Ready")
  [ "$n" -ge 2 ] && break
  sleep 10
done
$K get nodes

echo "2. Ingress aur Terraform..."
minikube -p mlops addons enable ingress
(cd terraform && terraform apply -auto-approve)

echo "3. hostPath fix background mein..."
( while true; do
    for n in mlops mlops-m02; do
      minikube -p mlops ssh -n $n "sudo mkdir -p /tmp/hostpath-provisioner/kubeflow && sudo chmod -R 777 /tmp/hostpath-provisioner/kubeflow" >/dev/null 2>&1
    done
    $K get pods -n kubeflow --no-headers 2>/dev/null | grep -E "mysql|seaweed" | grep -vE "Running|Pending|ContainerCreating" | awk '{print $1}' | xargs -r $K delete pod -n kubeflow >/dev/null 2>&1
    sleep 30
  done ) &
FIX=$!
trap 'kill $FIX 2>/dev/null' EXIT

echo "4. Kubeflow install (20-30 minute)..."
bash scripts/install_kubeflow.sh

echo "5. MLflow..."
$K apply -f k8s/mlflow.yaml
$K rollout status deploy/mlflow -n mlflow --timeout=600s

echo "6. Image, pipeline, deploy..."
bash jenkins/run.sh build 7
bash jenkins/run.sh load 7
bash jenkins/run.sh pipeline 7
bash jenkins/run.sh deploy 7
bash jenkins/run.sh verify 7

echo "REBUILD KHATAM. Ab ./start.sh ya ./demo.sh chalayein."
