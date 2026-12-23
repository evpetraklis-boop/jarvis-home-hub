import json
import urllib.request
from typing import Dict, Any, List

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
DEFAULT_MODEL = "llama3.2"

SITUATIONS = ["Ernst", "Sarkasmus/Witz", "Alltag", "Streit/Problem", "Plan/Idee"]
INFO_TYPES = ["Vorliebe", "Abneigung", "Gesprächsthema", "Aufgabe", "Termin", "Unwichtig"]
WEIGHTS = ["hoch", "mittel", "niedrig"]

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "tags": {"type": "string"},
        "situation": {"type": "string", "enum": SITUATIONS},
        "info_type": {"type": "string", "enum": INFO_TYPES},
        "weight": {"type": "string", "enum": WEIGHTS},
        "summary": {"type": "string"},
    },
    "required": ["title", "tags", "situation", "info_type", "weight", "summary"],
}

def _fallback_classify(transcript: str) -> Dict[str, Any]:
    t = (transcript or "").strip()
    low = t.lower()
    situation, info_type, weight = "Alltag", "Gesprächsthema", "mittel"
    if any(w in low for w in ["termin", "morgen", "übermorgen", "uhr", "montag", "dienstag", "mittwoch", "donnerstag", "freitag"]):
        info_type, weight = "Termin", "hoch"
    elif any(w in low for w in ["muss", "nicht vergessen", "aufgabe", "einkaufen", "bestellen", "erledigen"]):
        info_type, weight = "Aufgabe", "hoch"
    elif any(w in low for w in ["idee", "plan", "projekt", "könnten", "lass uns"]):
        situation, weight = "Plan/Idee", "hoch"
    elif any(w in low for w in ["mag nicht", "hasse", "nervt", "bloß nicht"]):
        info_type = "Abneigung"
    elif any(w in low for w in ["liebe", "mag ich", "gefällt", "lieblings"]):
        info_type = "Vorliebe"
    return {
        "title": " ".join(t.split()[:5]) if t else "Sprachclip",
        "tags": info_type.lower(),
        "situation": situation,
        "info_type": info_type,
        "weight": weight,
        "summary": t[:220],
        "engine": "regel-fallback",
    }

def classify_transcript(transcript: str, feedback_examples: List[Dict[str, Any]] = None, model: str = DEFAULT_MODEL) -> Dict[str, Any]:
    if not transcript or not transcript.strip():
        return _fallback_classify("")

    examples_txt = ""
    if feedback_examples:
        lines = [
            f"- Sprecher={ex.get('speaker_name')}, Situation={ex.get('situation')}, "
            f"Info={ex.get('info_type')}, Gewicht={ex.get('weight')}, Notiz={ex.get('note','')}"
            for ex in feedback_examples[:6]
        ]
        examples_txt = "\nBisherige Nutzer-Korrekturen:\n" + "\n".join(lines) + "\n"

    prompt = (
        "Ordne das folgende deutsche Audio-Transkript für Jarvis ein.\n"
        f"{examples_txt}\n"
        f"Transkript:\n\"\"\"{transcript.strip()}\"\"\"\n\n"
        "Antworte strikt im JSON-Schema: kurzer Titel (max 5 Wörter), Komma-getrennte Tags, "
        "Situation, Info-Art, Gewicht und eine knappe 1-Satz-Zusammenfassung."
    )

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "format": SCHEMA,
        "stream": False,
        "options": {"temperature": 0.1},
    }

    try:
        req = urllib.request.Request(
            OLLAMA_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        parsed = json.loads(data.get("message", {}).get("content", "{}"))
        if parsed.get("situation") not in SITUATIONS:
            parsed["situation"] = "Alltag"
        if parsed.get("info_type") not in INFO_TYPES:
            parsed["info_type"] = "Gesprächsthema"
        if parsed.get("weight") not in WEIGHTS:
            parsed["weight"] = "mittel"
        parsed["engine"] = f"ollama:{model}"
        return parsed
    except Exception:
        return _fallback_classify(transcript)
