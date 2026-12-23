import os, json, datetime, urllib.request, sys
sys.path.append(r"C:\Jarvis_System\core")
import media_sorter
BASE = r"C:\Jarvis_System"
MEM_FILE = os.path.join(BASE, "memory", "personen_gedaechtnis.json")
MEDIA_DIR = os.path.join(BASE, "media")
MODEL = "qwen2.5:14b"
def load_mem():
    try:
        with open(MEM_FILE, "r", encoding="utf-8-sig") as f: return json.load(f)
    except: return {}
def save_mem(data):
    with open(MEM_FILE, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)
def scan_media():
    inv = {}
    for root, _, files in os.walk(MEDIA_DIR):
        rel = os.path.relpath(root, MEDIA_DIR)
        if files: inv[rel] = files
    return inv
def ask_ollama(prompt):
    req = urllib.request.Request("http://localhost:11434/api/generate", data=json.dumps({"model": MODEL, "prompt": prompt, "stream": False}).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r: return json.loads(r.read().decode("utf-8"))["response"]
print("=== JARVIS CORE ONLINE === (Beenden mit: exit)")
while True:
    user_in = input("\nDu: ").strip()
    if not user_in: continue
    if user_in.lower() in ["exit", "quit", "beenden"]: break
    mem = load_mem()
    media_sorter.sort_music()
    media = scan_media()
    heute = datetime.date.today().isoformat()
    sys_prompt = f"Du bist Jarvis, ein lokaler persoenlicher Assistent. Antworte kurz, direkt und locker auf Deutsch.\nDatum: {heute}\nPersonen-Gedaechtnis: {json.dumps(mem, ensure_ascii=False)}\nMedien-Dateien: {json.dumps(media, ensure_ascii=False)}\nRegeln:\n1. Wenn der Nutzer eine neue Info ueber eine Person nennt, schreibe ganz ans Ende deiner Antwort in einer neuen Zeile exakt: SAVE_JSON:{{\"person\": \"Name\", \"fakt\": \"Info ({heute})\"}}\n2. Pruefe dabei auf Gemeinsamkeiten mit anderen Personen oder Widersprueche zu alten Eintraegen und erwaehne sie kurz.\n3. Wenn nach Personen oder Medien gefragt wird, antworte anhand der Daten oben.\nEingabe: {user_in}"
    reply = ask_ollama(sys_prompt)
    if "SAVE_JSON:" in reply:
        text_part, json_part = reply.split("SAVE_JSON:", 1)
        print(f"\nJarvis: {text_part.strip()}")
        try:
            info = json.loads(json_part.strip().splitlines()[0])
            p = info["person"]
            mem.setdefault(p, []).append(info["fakt"])
            save_mem(mem)
            print(f"[Gespeichert bei {p}]")
        except Exception as e: print(f"[Speicher-Hinweis: {e}]")
    else:
        print(f"\nJarvis: {reply.strip()}")