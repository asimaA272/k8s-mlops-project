#!/usr/bin/env bash
# Windows Jenkins is script ko WSL ke andar chalata hai
set -euo pipefail
STAGE="$1"
BUILD="${2:-test}"
export PATH="$HOME/.local/bin:/usr/local/bin:$PATH"
export IMAGE="iris-ml:build-$BUILD"
KFP_PY="$HOME/venv/bin/python"

case "$STAGE" in
  check)
    echo "WSL user: $(whoami)"
    for tool in docker minikube kubectl curl; do command -v "$tool"; done
    test -x "$KFP_PY" && echo "$KFP_PY"
    docker info --format 'Docker: {{.ServerVersion}}'
    kubectl --context mlops get nodes
    echo "CHECK OK"
    ;;
  build)
    docker build -t "$IMAGE" ml
    ;;
  load)
    minikube -p mlops image load "$IMAGE"
    ;;
  pipeline)
    kubectl --context mlops port-forward -n kubeflow svc/ml-pipeline-ui 8085:80 >pf.log 2>&1 &
    PF=$!
    trap 'kill $PF 2>/dev/null || true' EXIT
    sleep 8
    cd ml
    "$KFP_PY" pipeline.py
    "$KFP_PY" submit.py
    ;;
  deploy)
    sed "s|image: iris-ml:1.0|image: $IMAGE|" serving/serving.yaml | kubectl --context mlops apply -f -
    kubectl --context mlops rollout status deploy/iris-model -n serving --timeout=600s
    ;;
  verify)
    kubectl --context mlops get deploy,rs,pods -n serving -o wide
    ;;
  *)
    echo "Unknown stage: $STAGE"
    exit 1
    ;;
esac
