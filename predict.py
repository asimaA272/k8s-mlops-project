import csv, json, sys, urllib.request

cols = ["sepal_length", "sepal_width", "petal_length", "petal_width"]
names = ["setosa", "versicolor", "virginica"]
path = sys.argv[1] if len(sys.argv) > 1 else "mera_data.csv"

with open(path) as f:
    rows = list(csv.DictReader(f))

records = [{c: float(r[c]) for c in cols} for r in rows]
req = urllib.request.Request(
    "http://127.0.0.1:18090/invocations",
    data=json.dumps({"dataframe_records": records}).encode(),
    headers={"Host": "iris.local", "Content-Type": "application/json"},
)
preds = json.loads(urllib.request.urlopen(req, timeout=30).read())["predictions"]

with open("result.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(cols + ["prediction"])
    for r, p in zip(records, preds):
        w.writerow([r[c] for c in cols] + [names[int(p)]])
        print(*[r[c] for c in cols], "->", names[int(p)])

if "species" in rows[0]:
    ok = sum(names[int(p)] == r["species"] for r, p in zip(rows, preds))
    print(f"Accuracy: {ok}/{len(rows)} = {ok/len(rows):.2%}")
