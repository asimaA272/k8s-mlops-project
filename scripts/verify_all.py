"""Poore project ki read-only jaanch (cluster mein kuch nahin badalti)."""
import glob, json, os, re, subprocess, time, urllib.request

ROOT = os.path.expanduser("~/k8s-mlops-project")
K = ["kubectl", "--context", "mlops"]
JENKINS = "/mnt/c/Users/HAJI SAHAB/.jenkins/jobs/iris-mlops/builds"
results = []

def sh(cmd, cwd=ROOT):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300)
    return p.returncode, (p.stdout + p.stderr).strip()

def get(cmd):
    code, out = sh(cmd)
    if code:
        raise RuntimeError(out[-300:])
    return out

def kj(*args):
    p = subprocess.run(K + list(args) + ["-o", "json"], capture_output=True, text=True, timeout=120, check=True)
    return json.loads(p.stdout)

def http(url, body=None, headers=None):
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers or {}), timeout=30) as r:
        raw = r.read().decode()
    return json.loads(raw) if raw.strip().startswith(("{", "[")) else raw

def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" : {detail}" if detail else ""))

def section(title, func):
    print(f"\n===== {title} =====")
    try:
        func()
    except Exception as e:
        check(title + " (jaanch ruk gayi)", False, str(e)[:300])

def forward(ns, svc, local, remote):
    p = subprocess.Popen(K + ["port-forward", "-n", ns, "svc/" + svc, f"{local}:{remote}"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(6)
    return p

def terraform():
    tf = os.path.join(ROOT, "terraform")
    code, out = sh(["terraform", "state", "list"], tf)
    print(out)
    check("1-2 Terraform state mein resources", code == 0 and "null_resource.minikube" in out)
    code, out = sh(["terraform", "plan", "-detailed-exitcode", "-no-color", "-input=false"], tf)
    print(out[-400:])
    check("2.4 plan: koi change baqi nahin", code == 0)

def cluster():
    nodes = kj("get", "nodes")["items"]
    ready = [n["metadata"]["name"] for n in nodes
             if any(c["type"] == "Ready" and c["status"] == "True" for c in n["status"]["conditions"])]
    check("3.1 Minikube 2 nodes Ready", len(ready) == 2, ", ".join(ready))
    pods = kj("get", "pods", "-A")["items"]
    bad, restarts, old = [], [], []
    for p in pods:
        name = p["metadata"]["namespace"] + "/" + p["metadata"]["name"]
        phase = p["status"].get("phase")
        cs = p["status"].get("containerStatuses", [])
        job = "workflows.argoproj.io/workflow" in p["metadata"].get("labels", {})
        if phase == "Succeeded":
            continue
        if job and phase == "Failed":
            old.append(name)
        elif phase != "Running" or not cs or not all(c["ready"] for c in cs):
            bad.append(f"{name} ({phase})")
        n = sum(c["restartCount"] for c in cs)
        if n:
            restarts.append(f"{name}={n}")
    print("Kul pods:", len(pods))
    print("Restart ginti (maloomat):", ", ".join(restarts) or "koi nahin")
    if old:
        print("Purane fail pipeline pods (maloomat):", ", ".join(old))
    check("3.3 Saare pods Running/Completed aur ready", not bad, "; ".join(bad))
    print(get(K + ["get", "pvc", "-A"]))
    pvcs = kj("get", "pvc", "-A")["items"]
    check("2.2 Storage: saare PVC Bound", pvcs and all(p["status"]["phase"] == "Bound" for p in pvcs))

def kubeflow():
    pf = forward("kubeflow", "ml-pipeline-ui", 18091, 80)
    try:
        base = "http://127.0.0.1:18091/apis/v2beta1"
        pipes = [p["display_name"] for p in http(base + "/pipelines?page_size=100").get("pipelines", [])]
        check("3.4/4.4 UI/API aur uploaded pipeline", "iris-mlops-pipeline" in pipes, ", ".join(pipes))
        exps = [e["display_name"] for e in http(base + "/experiments?page_size=100").get("experiments", [])]
        check("4.5 Experiment", "iris-experiment" in exps, ", ".join(exps))
        runs = http(base + "/runs?page_size=100&sort_by=created_at%20desc").get("runs", [])
        for r in runs[:5]:
            print("run:", r["display_name"], r["state"])
        check("4.5 Sab se nayi run SUCCEEDED", runs and runs[0]["state"] == "SUCCEEDED")
        tasks = http(base + "/runs/" + runs[0]["run_id"]).get("run_details", {}).get("task_details", [])
        states = {t.get("display_name", "?"): t.get("state") for t in tasks}
        for name, state in states.items():
            print("  step:", name, state)
        for step in ("preprocess", "train", "evaluate", "package"):
            hit = [s for n, s in states.items() if step in n.lower() and not n.lower().endswith("driver")]
            check(f"4.2/4.6 step {step}", hit and all(s in ("SUCCEEDED", "SKIPPED") for s in hit), str(hit))
    finally:
        pf.terminate()

def pipeline_logs():
    pods = kj("get", "pods", "-n", "kubeflow", "-l", "workflows.argoproj.io/workflow")["items"]
    pods.sort(key=lambda p: p["metadata"]["creationTimestamp"], reverse=True)
    found = []
    for p in pods[:20]:
        _, out = sh(K + ["logs", "-n", "kubeflow", p["metadata"]["name"], "--all-containers=true"])
        found += [l for l in out.splitlines() if re.search(r"iris-classifier v\d+ -> (Staging|Production)", l)]
        if found:
            break
    print("\n".join(found))
    text = " ".join(found)
    check("5.2 Log mein Staging phir Production",
          "-> Staging" in text and "-> Production" in text and text.find("-> Staging") < text.find("-> Production"))

def registry():
    pf = forward("mlflow", "mlflow", 15002, 5000)
    try:
        api = "http://127.0.0.1:15002/api/2.0/mlflow"
        vs = http(api + "/model-versions/search?filter=name%3D%27iris-classifier%27").get("model_versions", [])
        for v in sorted(vs, key=lambda v: int(v["version"])):
            print("version", v["version"], v.get("current_stage"), v.get("status"))
        prod = [v for v in vs if v.get("current_stage") == "Production"]
        check("5.1 Model registry mein registered", vs, f"{len(vs)} versions")
        check("5.2 Sirf ek version Production mein", len(prod) == 1)
        v = prod[0]
        check("Production version READY", v.get("status") == "READY", "version " + v["version"])
        alias = http(api + "/registered-models/alias?name=iris-classifier&alias=champion")["model_version"]
        check("champion alias Production par", alias["version"] == v["version"])
        run = http(api + "/runs/get?run_id=" + v["run_id"])["run"]
        metrics = {m["key"]: m["value"] for m in run["data"].get("metrics", [])}
        print("metrics:", metrics)
        print("params:", {p["key"]: p["value"] for p in run["data"].get("params", [])})
        check("4.7 Metrics mehfooz, accuracy >= 0.85",
              metrics.get("accuracy", 0) >= 0.85 and "f1_macro" in metrics)
        files = http(api + f"/artifacts/list?run_id={v['run_id']}&path=model").get("files", [])
        paths = [f["path"] for f in files]
        print("artifacts:", ", ".join(paths))
        check("4.7 Model files artifacts mein", any(p.endswith("model.pkl") for p in paths)
              and any(p.endswith("MLmodel") for p in paths))
    finally:
        pf.terminate()

def serving():
    print(get(K + ["get", "deploy,rs,pods,svc,ingress", "-n", "serving", "-o", "wide"]))
    d = kj("get", "deploy", "iris-model", "-n", "serving")
    want, ready = d["spec"]["replicas"], d["status"].get("readyReplicas", 0)
    check("6.1/7.1 MLflow serving, 3-5 ready replicas", 3 <= want <= 5 and ready == want, f"{ready}/{want}")
    c = d["spec"]["template"]["spec"]["containers"][0]
    print("image:", c["image"])
    check("6.1 MLflow Production model serve ho raha hai",
          "models:/iris-classifier/Production" in " ".join(c.get("command", []) + c.get("args", [])))
    pods = [p for p in kj("get", "pods", "-n", "serving", "-l", "app=iris-model")["items"]
            if not p["metadata"].get("deletionTimestamp")]
    spread = {}
    for p in pods:
        spread[p["spec"].get("nodeName")] = spread.get(p["spec"].get("nodeName"), 0) + 1
    check("7.8 Pods 2 nodes par taqseem", len(spread) == 2, str(spread))
    rs = [r for r in kj("get", "rs", "-n", "serving")["items"] if r["status"].get("readyReplicas", 0) >= 3]
    check("7.1 ReplicaSet", len(rs) == 1)

def nginx():
    pf = forward("ingress-nginx", "ingress-nginx-controller", 18090, 80)
    try:
        base, host = "http://127.0.0.1:18090", {"Host": "iris.local"}
        names = ["setosa", "versicolor", "virginica"]
        cols = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
        samples = [[5.1, 3.5, 1.4, 0.2], [7.0, 3.2, 4.7, 1.4], [6.3, 3.3, 6.0, 2.5]]
        body = {"dataframe_records": [dict(zip(cols, s)) for s in samples]}
        got = http(base + "/invocations", body, dict(host, **{"Content-Type": "application/json"}))["predictions"]
        for i, g in enumerate(got):
            print("umeed:", names[i], "| model:", names[int(g)])
        check("Model ke 3 namoona jawab sahi", [int(g) for g in got] == [0, 1, 2], str(got))
        for _ in range(30):
            http(base + "/ping", headers=host)
        time.sleep(3)
        logs = get(K + ["logs", "-n", "ingress-nginx", "deploy/ingress-nginx-controller", "--since=60s"])
        count = {}
        for line in logs.splitlines():
            m = re.search(r"\[serving-iris-model-80\].*?(\d+\.\d+\.\d+\.\d+:8080)", line)
            if "GET /ping" in line and m:
                count[m.group(1)] = count.get(m.group(1), 0) + 1
        for ip, n in count.items():
            print("pod", ip, "->", n, "requests")
        check("7.9 Nginx requests kai pods mein baant raha hai", len(count) >= 2, f"{len(count)} pods")
    finally:
        pf.terminate()

def jenkins():
    builds = glob.glob(glob.escape(JENKINS) + "/*/build.xml")
    builds.sort(key=lambda f: int(os.path.basename(os.path.dirname(f))))
    last = builds[-1]
    text = open(last, encoding="utf-8", errors="replace").read()
    m = re.search(r"<result>(\w+)</result>", text)
    check("Workflow: Jenkins ki aakhri build SUCCESS", m and m.group(1) == "SUCCESS",
          "build " + os.path.basename(os.path.dirname(last)))

def github():
    files = get(["git", "ls-files"]).splitlines()
    print("\n".join(files))
    need = ["terraform/main.tf", "terraform/variables.tf", "terraform/providers.tf", "ml/steps.py",
            "ml/pipeline.py", "ml/submit.py", "ml/Dockerfile", "ml/iris_pipeline.yaml", "k8s/mlflow.yaml",
            "serving/serving.yaml", "jenkins/Jenkinsfile", "jenkins/run.sh",
            "scripts/install_kubeflow.sh", "scripts/verify_all.py", "README.md"]
    missing = [f for f in need if f not in files]
    check("GitHub: zaroori files git mein", not missing, "missing: " + ", ".join(missing) if missing else "")
    check("tfstate/log git mein nahin", not any(".tfstate" in f or f.endswith(".log") for f in files))
    head = get(["git", "rev-parse", "HEAD"])
    remote = get(["git", "ls-remote", "origin", "refs/heads/main"])
    check("GitHub: latest commit push", remote.startswith(head))
    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    check("Submission: README mein video link", re.search(r"(?i)video link:.*https?://", readme))

for title, func in [("TERRAFORM", terraform), ("KUBERNETES", cluster), ("KUBEFLOW", kubeflow),
                    ("PIPELINE LOGS", pipeline_logs), ("MLFLOW", registry), ("SERVING", serving),
                    ("NGINX aur MODEL", nginx), ("JENKINS", jenkins), ("GITHUB", github)]:
    section(title, func)

failed = [n for n, ok in results if not ok]
print(f"\n===== NATEEJA: {len(results) - len(failed)}/{len(results)} PASS =====")
for n in failed:
    print("FAIL:", n)
