#!/usr/bin/env bash
K="kubectl --context mlops"
$K port-forward -n mlflow svc/mlflow 15005:5000 >/dev/null 2>&1 & A=$!
$K port-forward -n ingress-nginx svc/ingress-nginx-controller 18095:80 >/dev/null 2>&1 & B=$!
trap 'kill $A $B 2>/dev/null' EXIT
sleep 6

echo; echo "===== 1. MINIKUBE: 2 NODES ====="
$K get nodes

echo; echo "===== 2. KUBEFLOW: pods (Running ke ilawa koi hai?) ====="
$K get pods -n kubeflow --no-headers | awk '{print $3}' | sort | uniq -c

echo; echo "===== 3. MLFLOW: model registry aur metrics ====="
python3 - <<'PY'
import json, urllib.request
api = "http://127.0.0.1:15005/api/2.0/mlflow"
def g(u): return json.load(urllib.request.urlopen(api + u, timeout=20))
vs = g("/model-versions/search?filter=name%3D%27iris-classifier%27")["model_versions"]
for v in sorted(vs, key=lambda v: int(v["version"])):
    print("iris-classifier version", v["version"], "->", v["current_stage"])
prod = [v for v in vs if v["current_stage"] == "Production"][0]
run = g("/runs/get?run_id=" + prod["run_id"])["run"]["data"]
for m in run["metrics"]: print("metric:", m["key"], "=", round(m["value"], 4))
for p in run["params"]: print("param :", p["key"], "=", p["value"])
PY

echo; echo "===== 4. SERVING: 3 replicas, 2 nodes par ====="
$K get deploy,rs -n serving
$K get pods -n serving -o wide

echo; echo "===== 5. NGINX ke raste model ki prediction ====="
python3 - <<'PY'
import json, urllib.request
cols = ["sepal_length","sepal_width","petal_length","petal_width"]
names = ["setosa","versicolor","virginica"]
s = [[5.1,3.5,1.4,0.2],[7.0,3.2,4.7,1.4],[6.3,3.3,6.0,2.5]]
req = urllib.request.Request("http://127.0.0.1:18095/invocations",
  data=json.dumps({"dataframe_records":[dict(zip(cols,x)) for x in s]}).encode(),
  headers={"Host":"iris.local","Content-Type":"application/json"})
p = json.load(urllib.request.urlopen(req, timeout=30))["predictions"]
for x, y in zip(s, p): print(x, "->", names[int(y)])
PY

echo; echo "===== 6. LOAD BALANCING: 30 requests, kis pod ko kitni ====="
for i in $(seq 1 30); do curl -s -o /dev/null -H "Host: iris.local" http://127.0.0.1:18095/ping; done
sleep 3
$K logs -n ingress-nginx deploy/ingress-nginx-controller --since=40s | grep "GET /ping" \
  | grep -oE '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+:8080' | sort | uniq -c
echo; echo "DEMO KHATAM"
