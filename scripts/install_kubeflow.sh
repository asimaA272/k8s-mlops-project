#!/usr/bin/env bash
# Kubeflow Pipelines 2.15.0 install (kubectl apply -k)
set -euo pipefail
[ -d "$HOME/argo-workflows" ] || git clone --depth 1 --branch v3.7.3 https://github.com/argoproj/argo-workflows.git "$HOME/argo-workflows"
git config --global url."file://$HOME/argo-workflows".insteadOf "https://github.com/argoproj/argo-workflows"
[ -d "$HOME/kfp" ] || git clone --depth 1 --branch 2.15.0 --filter=blob:none --sparse https://github.com/kubeflow/pipelines.git "$HOME/kfp"
git -C "$HOME/kfp" sparse-checkout set manifests/kustomize
cd "$HOME/kfp/manifests/kustomize"
kubectl --context mlops apply -k cluster-scoped-resources
kubectl --context mlops wait --for condition=established --timeout=120s crd/applications.app.k8s.io
kubectl --context mlops apply -k env/platform-agnostic
kubectl --context mlops wait --for=condition=Available deploy --all -n kubeflow --timeout=1800s
