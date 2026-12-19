"""Painel web: prompt -> plano validado -> storyboard -> render -> QA -> custo.
Roda local e na VPS Ubuntu: python3 server.py (porta 8000, atrás de Caddy/HTTPS)."""
import os, json, uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from adapters import get_director, validate
from render import render
BASE=os.path.dirname(os.path.abspath(__file__)); JOBS=os.path.join(BASE,"jobs"); os.makedirs(JOBS,exist_ok=True)
HTML="""<!doctype html><meta charset=utf-8><title>Novo sistema de vídeos</title>
<body style="font-family:sans-serif;max-width:760px;margin:40px auto;padding:0 16px">
<h1>Vídeo por prompt</h1><p>Estilo RicksClips3000. IA atual: <b>mock local, custo US$ 0</b>.
Trocar depois em <code>AI_PROVIDER=gemini|openai</code>, sem mudar o sistema.</p>
<input id=p style="width:75%;padding:12px" placeholder="Ex.: caixa de loteria que sempre perde">
<button onclick="go()" style="padding:12px">Gerar prova</button><pre id=o></pre><div id=r></div>
<script>async function go(){o.textContent='gerando...';let r=await fetch('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt:p.value})});let j=await r.json();o.textContent=JSON.stringify(j,null,2);if(j.video)document.getElementById('r').innerHTML='<video controls width=360 src="'+j.video+'"></video><br><img width=720 src="'+j.qa+'">';}</script>"""
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=="/": return self.send(HTML.encode(),"text/html")
        path=os.path.normpath(os.path.join(BASE,self.path.lstrip("/")))
        if path.startswith(BASE) and os.path.isfile(path):
            ct="video/mp4" if path.endswith(".mp4") else "image/jpeg"
            return self.send(open(path,"rb").read(),ct)
        self.send(b"404","text/plain",404)
    def do_POST(self):
        if self.path!="/api/jobs": return self.send(b"404","text/plain",404)
        data=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))) or b"{}")
        plan=get_director().plan(data.get("prompt","")); erros=validate(plan)
        if erros: return self.send(json.dumps({"erros":erros}).encode(),"application/json",422)
        job=uuid.uuid4().hex[:8]; out=os.path.join(JOBS,job)
        mp4,qa=render(plan,out); json.dump(plan,open(os.path.join(out,"plano.json"),"w"),ensure_ascii=False,indent=2)
        self.send(json.dumps({"job":job,"custo_usd":plan["custo_usd"],"provedor":plan["provedor"],
          "video":f"/jobs/{job}/prova.mp4","qa":f"/jobs/{job}/qa-sheet.jpg","plano":plan},ensure_ascii=False).encode(),"application/json")
    def send(self,body,ct,code=200):
        self.send_response(code); self.send_header("Content-Type",ct); self.send_header("Content-Length",len(body)); self.end_headers(); self.wfile.write(body)
    def log_message(self,*a): pass
if __name__=="__main__":
    print("http://localhost:8000"); HTTPServer(("0.0.0.0",8000),H).serve_forever()
