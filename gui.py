import json, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

BACKEND = "http://127.0.0.1:18090/invocations"

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>Iris Model Demo</title>
<style>
body{font-family:Arial,sans-serif;max-width:760px;margin:30px auto;padding:0 15px;background:#f4f6f8}
h1{color:#2c3e50} .card{background:#fff;padding:20px;border-radius:10px;box-shadow:0 1px 4px #0003;margin-bottom:20px}
label{display:block;margin-top:10px;font-weight:bold} input[type=number]{width:100%;padding:8px;font-size:16px}
button{margin-top:15px;padding:10px 18px;font-size:16px;border:0;border-radius:6px;background:#2d7ff9;color:#fff;cursor:pointer}
button.s{background:#7f8c8d;margin-right:6px} #out{font-size:26px;margin-top:15px;font-weight:bold;color:#27ae60}
table{width:100%;border-collapse:collapse} th,td{border:1px solid #ddd;padding:6px;text-align:center}
th{background:#ecf0f1}
</style></head><body>
<h1>Iris Model (Kubernetes par serving)</h1>
<div class="card">
<h3>1. Ek phool ki naapein daalein (cm)</h3>
<button class="s" onclick="fill(5.1,3.5,1.4,0.2)">Setosa sample</button>
<button class="s" onclick="fill(7.0,3.2,4.7,1.4)">Versicolor sample</button>
<button class="s" onclick="fill(6.3,3.3,6.0,2.5)">Virginica sample</button>
<label>Sepal length</label><input type="number" step="0.1" id="sl" value="5.1">
<label>Sepal width</label><input type="number" step="0.1" id="sw" value="3.5">
<label>Petal length</label><input type="number" step="0.1" id="pl" value="1.4">
<label>Petal width</label><input type="number" step="0.1" id="pw" value="0.2">
<button onclick="one()">Predict</button>
<div id="out"></div>
</div>
<div class="card">
<h3>2. CSV file se bohat saare samples</h3>
<p>CSV mein columns: sepal_length, sepal_width, petal_length, petal_width (optional: species)</p>
<input type="file" id="f" accept=".csv"> <button onclick="bulk()">Predict CSV</button>
<div id="acc" style="margin-top:10px;font-weight:bold"></div>
<table id="t"></table>
</div>
<script>
const names=["setosa","versicolor","virginica"];
const cols=["sepal_length","sepal_width","petal_length","petal_width"];
function fill(a,b,c,d){sl.value=a;sw.value=b;pl.value=c;pw.value=d;out.textContent="";}
async function send(rows){
  const r=await fetch("/predict",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({dataframe_records:rows})});
  const j=await r.json(); if(!r.ok) throw new Error(j.error||"error"); return j.predictions;
}
async function one(){
  try{
    const row={sepal_length:+sl.value,sepal_width:+sw.value,petal_length:+pl.value,petal_width:+pw.value};
    const p=await send([row]); out.textContent="Model ka jawab: "+names[p[0]];
  }catch(e){out.style.color="red";out.textContent="Error: "+e.message;}
}
async function bulk(){
  const file=f.files[0]; if(!file){alert("Pehle CSV chunein");return;}
  const lines=(await file.text()).trim().split(/\\r?\\n/);
  const head=lines[0].split(",").map(s=>s.trim());
  const data=lines.slice(1).map(l=>{const v=l.split(",");const o={};head.forEach((h,i)=>o[h]=v[i]);return o;});
  const rows=data.map(o=>{const r={};cols.forEach(c=>r[c]=parseFloat(o[c]));return r;});
  const p=await send(rows);
  let ok=0,has=head.includes("species");
  let html="<tr>"+cols.map(c=>"<th>"+c+"</th>").join("")+"<th>Model</th>"+(has?"<th>Asli</th><th>Sahi?</th>":"")+"</tr>";
  data.forEach((o,i)=>{
    const m=names[p[i]]; let extra="";
    if(has){const good=m===o.species.trim(); if(good)ok++; extra="<td>"+o.species+"</td><td>"+(good?"✅":"❌")+"</td>";}
    html+="<tr>"+cols.map(c=>"<td>"+o[c]+"</td>").join("")+"<td><b>"+m+"</b></td>"+extra+"</tr>";
  });
  t.innerHTML=html;
  acc.textContent=has?("Accuracy: "+ok+"/"+data.length+" = "+(100*ok/data.length).toFixed(1)+"%"):"";
}
</script></body></html>"""

class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body if isinstance(body, bytes) else body.encode())

    def do_GET(self):
        self._send(200, PAGE, "text/html; charset=utf-8")

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            req = urllib.request.Request(BACKEND, data=self.rfile.read(n),
                headers={"Host": "iris.local", "Content-Type": "application/json"})
            self._send(200, urllib.request.urlopen(req, timeout=30).read())
        except Exception as e:
            self._send(500, json.dumps({"error": str(e)}))

print("GUI chal raha hai: http://localhost:8000  (band karne ke liye Ctrl+C)")
HTTPServer(("0.0.0.0", 8000), H).serve_forever()
