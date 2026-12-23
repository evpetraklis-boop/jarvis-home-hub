import datetime
import json
import os
import shutil
import urllib.request

MEMORY_FILE = r"C:\Jarvis_System\04_Gedaechtnis\personen_gedaechtnis.json"
BACKUP_FILE = r"C:\Jarvis_System\04_Gedaechtnis\personen_gedaechtnis_backup.json"
OLLAMA_URL = "http://localhost:11434/api/generate"


def normalize_memory(raw):
    """Wandelt alte Listen-Eintraege sicher in Kontext-Eintraege um."""
    if not isinstance(raw, dict):
        return {}
    normalized = {}
    for person, entries in raw.items():
        if not isinstance(entries, list):
            continue
        normalized[person] = []
        for item in entries:
            if isinstance(item, dict) and "fakt" in item:
                normalized[person].append(item)
            elif isinstance(item, str):
                normalized[person].append({
                    "fakt": item,
                    "datum": "unbekannt",
                    "themen": ["allgemein"],
                    "quelle": "frueherer_eintrag"
                })
    return normalized


def load_memory():
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        norm = normalize_memory(data)
        if data != norm:
            shutil.copy2(MEMORY_FILE, BACKUP_FILE)
            save_memory(norm)
        return norm
    return {}


def save_memory(memory):
    os.makedirs(os.path.dirname(MEMORY_FILE), exist_ok=True)
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, ensure_ascii=False, indent=4)


def ask_jarvis(prompt):
    data = json.dumps({
        "model": "jarvis",
        "prompt": prompt,
        "stream": False
    }).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_URL,
        data=data,
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))["response"]


def is_question(text):
    t = text.strip().lower()
    if t.endswith("?"):
        return True
    starters = (
        "wer ", "was ", "wann ", "wo ", "warum ", "wie ", "welche ", "welcher ", "welches ",
        "weisst du", "weißt du", "erinnerst du", "was habe ich", "was weiss ich", "was weiß ich"
    )
    return t.startswith(starters)


def answer_question(question, memory):
    if not memory:
        return "Dein Gedaechtnis ist noch leer. Gib zuerst ein paar Gespraeche ein."

    # Alle Eintraege kompakt fuer den Abgleich aufbereiten
    kontext_zeilen = []
    for person, eintraege in memory.items():
        for e in eintraege:
            themen = ", ".join(e.get("themen", []))
            datum = e.get("datum", "unbekannt")
            fakt = e.get("fakt", "")
            kontext_zeilen.append(f"- Person: {person} | Datum: {datum} | Themen: [{themen}] | Fakt: {fakt}")

    alle_infos = "\n".join(kontext_zeilen)

    prompt = f"""Du bist Jarvis. Beantworte die Frage des Nutzers ausschliesslich auf Basis der folgenden gespeicherten Life-Bibliothek.
Verknuepfe passende Fakten ueber Personen hinweg, wenn es thematisch hilft.
Wenn etwas nicht in den Daten steht, sag klar, dass dazu nichts gespeichert ist – erfinde nichts dazu.
Antworte kurz, klar und direkt auf Deutsch.

Gespeicherte Daten:
{alle_infos}

Frage: {question}"""

    return ask_jarvis(prompt).strip()


def process_conversation(text, memory):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    # Passiver Kontext-Check bei erwaehnten Namen
    for person, eintraege in memory.items():
        if person.lower() in text.lower() and eintraege:
            print(f"\n[!] KONTEXT ZU {person.upper()}:")
            for e in eintraege[-3:]:
                print(f"    - {e.get('fakt')} ({e.get('datum', 'unbekannt')})")
            print("")

    analyse_prompt = f"""Analysiere diesen Gespraechsmitschnitt. Extrahiere NUR relevante Fakten ueber Personen (Vorlieben, Abneigungen, Geburtstage, Plaene, Erwaehnungen ueber andere Personen, anvertraute Infos).
Ignoriere belanglosen Smalltalk.
Ordne jedem Fakt 1 bis 3 kurze Themen-Tags zu (z. B. "essen", "trinken", "plaene", "familie", "arbeit").

Antworte AUSSCHLIESSLICH im JSON-Format wie in diesem Beispiel:
{{
  "Anna": [
    {{"fakt": "Erwaehnte, dass Kevin morgen Nudeln kochen wollte", "themen": ["essen", "plaene"]}}
  ]
}}
Wenn es keine relevanten Fakten gibt, antworte nur mit: {{}}

Gespraech: {text}"""

    antwort = ask_jarvis(analyse_prompt)
    try:
        start = antwort.find("{")
        end = antwort.rfind("}") + 1
        if start == -1 or end == 0:
            print("[-] Keine neuen relevanten Fakten gefunden.")
            return memory

        neue_daten = json.loads(antwort[start:end])
        geaendert = False

        if isinstance(neue_daten, dict) and neue_daten:
            for person, items in neue_daten.items():
                if not isinstance(items, list):
                    continue
                if person not in memory:
                    memory[person] = []

                vorhandene_fakten = {x.get("fakt", "").strip().lower() for x in memory[person]}

                for entry in items:
                    if isinstance(entry, dict) and "fakt" in entry:
                        fakt = str(entry["fakt"]).strip()
                        themen = entry.get("themen", ["allgemein"])
                        if not isinstance(themen, list):
                            themen = [str(themen)]
                    elif isinstance(entry, str):
                        fakt = entry.strip()
                        themen = ["allgemein"]
                    else:
                        continue

                    if fakt and fakt.lower() not in vorhandene_fakten:
                        memory[person].append({
                            "fakt": fakt,
                            "datum": now_str,
                            "themen": themen,
                            "quelle": "gespraech"
                        })
                        vorhandene_fakten.add(fakt.lower())
                        geaendert = True
                        print(f"[+] Gespeichert [{person} | {', '.join(themen)}]: {fakt}")

        if geaendert:
            save_memory(memory)
        else:
            print("[-] Keine neuen relevanten Fakten gefunden.")

    except Exception as e:
        print(f"[!] Fehler beim Verarbeiten ({e}): {antwort}")

    return memory


print("=== JARVIS LIFE-BIBLIOTHEK & FRAGE-MODUS GESTARTET ===")
print("Schreib ein Gespraech zum Merken ODER stell eine Frage (z.B. 'Was weiss ich ueber Anna?').")
print("Tippe 'exit' zum Beenden.\n")

while True:
    nutzer_input = input("Du: ").strip()
    if not nutzer_input:
        continue
    if nutzer_input.lower() == "exit":
        break

    memory = load_memory()

    if is_question(nutzer_input):
        antwort = answer_question(nutzer_input, memory)
        print(f"\nJarvis: {antwort}\n")
    else:
        memory = process_conversation(nutzer_input, memory)

    print("-" * 55)