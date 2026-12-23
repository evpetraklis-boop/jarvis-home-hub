import json, os, datetime, urllib.request
from http.server import HTTPServer, BaseHTTPRequestHandler

MF = r"C:\Jarvis_System\04_Gedaechtnis\personen_gedaechtnis.json"
OU = "http://localhost:11434/api/generate"
PORT = 5000

def load_m():
    return json.load(open(MF, "r", encoding="utf-8")) if os.path.exists(MF) else {}

def save_m(m):
    os.makedirs(os.path.dirname(MF), exist_ok=True)
    json.dump(m, open(MF, "w", encoding="utf-8"), ensure_ascii=False, indent=4)

def ask(p):
    req = urllib.request.Request(OU, data=json.dumps({"model": "jarvis", "prompt": p, "stream": False}).encode("utf-8"), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=120).read().decode("utf-8"))["response"]

def handle(text):
    mem = load_m()
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    hw = []
    for person, entries in mem.items():
        if person.lower() in text.lower() and entries:
            fakten = [e.get("fakt", str(e)) if isinstance(e, dict) else str(e) for e in entries[-3:]]
            hw.append({"person": person, "fakten": fakten})
    prompt = "Analysiere dieses Gespraech. Extrahiere NUR relevante Fakten ueber Personen (Vorlieben, Abneigungen, Plaene, Erwaehnungen ueber andere Personen). Antworte als JSON-Objekt mit Person als Schluessel und Liste von Objekten mit fakt und themen. Wenn nichts relevant ist, antworte nur mit {}. Gespraech: " + text
    resp = ask(prompt)
    saved = []
    try:
        s, e = resp.find("{"), resp.rfind("}") + 1
        if s != -1 and e > 0:
            data = json.loads(resp[s:e])
            if isinstance(data, dict):
                for person, items in data.items():
                    if not isinstance(items, list): continue
                    mem.setdefault(person, [])
                    seen = {(x.get("fakt","") if isinstance(x,dict) else str(x)).strip().lower() for x in mem[person]}
                    for it in items:
                        fakt = (it.get("fakt","") if isinstance(it,dict) else str(it)).strip()
                        themen = it.get("themen",["allgemein"]) if isinstance(it,dict) else ["allgemein"]
                        if fakt and fakt.lower() not in seen:
                            mem[person].append({"fakt": fakt, "datum": now, "themen": themen, "quelle": "handy_mikro"})
                            seen.add(fakt.lower())
                            saved.append({"person": person, "fakt": fakt, "themen": themen})
                if saved: save_m(mem)
    except Exception as ex:
        print("[!] Fehler:", ex)
    return {"hinweise": hw, "neu_gespeichert": saved}

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(n).decode("utf-8"))
            res = handle(str(payload.get("text", "")).strip())
            print("[IN]", payload.get("text", ""))
            if res["hinweise"]: print("  [HINWEIS]", res["hinweise"])
            if res["neu_gespeichert"]: print("  [SAVED]", res["neu_gespeichert"])
            body = json.dumps(res, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
        except Exception as ex:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(ex)}).encode("utf-8"))
    def log_message(self, *a): pass

print("=== JARVIS SERVER AUF PORT 5000 ===")
HTTPServer(("0.0.0.0", PORT), H).serve_forever()
