#!/usr/bin/env bash
cd ~/k8s-mlops-project
K="kubectl --context mlops"
OK=0; TOTAL=0; MISSING=()
chk() { TOTAL=$((TOTAL+1)); if eval "$2" >/dev/null 2>&1; then OK=$((OK+1)); echo "[DONE]    $1"; else MISSING+=("$1"); echo "[MISSING] $1"; fi; }

echo "===== INFRASTRUCTURE ====="
chk "Docker chal raha hai"            "docker info"
chk "Minikube containers maujood"     "docker ps -a --format '{{.Names}}' | grep -q mlops"
chk "Cluster jawab deta hai"          "$K get nodes"
chk "2 nodes Ready"                   "[ \$($K get nodes --no-headers | grep -c ' Ready') -ge 2 ]"
chk "Namespaces mlflow aur serving"   "$K get ns mlflow serving"
chk "Terraform: No changes"           "cd terraform && terraform plan -detailed-exitcode -input=false -no-color"

echo; echo "===== KUBEFLOW ====="
chk "Kubeflow saare deployments ready" "[ -z \"\$($K get deploy -n kubeflow --no-headers | awk '{split(\$2,a,\"/\"); if (a[1]!=a[2]) print \$1}')\" ] && [ \$($K get deploy -n kubeflow --no-headers | wc -l) -gt 5 ]"
chk "Kubeflow UI (8085) khuli hai"    "curl -s -o /dev/null --max-time 5 http://127.0.0.1:8085"
chk "Pipeline run SUCCEEDED"          "$K get pods -n kubeflow --no-headers | grep -q 'iris-mlops-pipeline.*Completed'"

echo; echo "===== MLFLOW ====="
chk "MLflow pod Running"              "$K get pods -n mlflow --no-headers | grep -q ' 1/1 .*Running'"
chk "MLflow UI (5000) khuli hai"      "curl -s -o /dev/null --max-time 5 http://127.0.0.1:5000"
chk "Model Production mein"           "curl -s --max-time 10 'http://127.0.0.1:5000/api/2.0/mlflow/model-versions/search?filter=name%3D%27iris-classifier%27' | grep -q Production"

echo; echo "===== SERVING AUR NGINX ====="
chk "Serving 3/3 replicas ready"      "$K get deploy iris-model -n serving --no-headers | grep -q ' 3/3'"
chk "Pods 2 nodes par"                "[ \$($K get pods -n serving -o wide --no-headers | awk '{print \$7}' | sort -u | wc -l) -ge 2 ]"
chk "Nginx ingress controller ready"  "$K get deploy ingress-nginx-controller -n ingress-nginx --no-headers | grep -q ' 1/1'"
chk "Ingress iris-ingress maujood"    "$K get ingress iris-ingress -n serving"
chk "Nginx se prediction (18090)"     "curl -s --max-time 10 -H 'Host: iris.local' -H 'Content-Type: application/json' -d '{\"dataframe_records\":[{\"sepal_length\":5.1,\"sepal_width\":3.5,\"petal_length\":1.4,\"petal_width\":0.2}]}' http://127.0.0.1:18090/invocations | grep -q predictions"

echo; echo "===== DEMO AUR JENKINS ====="
chk "GUI (8000) chal rahi hai"        "curl -s -o /dev/null --max-time 5 http://127.0.0.1:8000"
chk "Jenkins (Windows 8080) chal raha" "curl -s -o /dev/null --max-time 5 http://127.0.0.1:8080/login"

echo; echo "===== GITHUB AUR SUBMISSION ====="
chk "Git mein koi uncommitted file nahin" "[ -z \"\$(git status --short)\" ]"
chk "GitHub par latest commit push"   "[ \"\$(git rev-parse HEAD)\" = \"\$(git ls-remote origin refs/heads/main | cut -f1)\" ]"
chk "README mein video link"          "grep -Eiq 'video link:.*https?://' README.md"

PCT=$((OK*100/TOTAL))
echo; echo "======================================"
echo " PROGRESS: $OK / $TOTAL  ($PCT%)"
echo "======================================"
if [ ${#MISSING[@]} -gt 0 ]; then echo "BAQI KAAM:"; printf '  - %s\n' "${MISSING[@]}"; fi
echo; echo "NAYA (git mein nahin):"; git status --short | sed 's/^/  /'
