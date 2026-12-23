import os
import json
import urllib.request
from datetime import datetime

BASE_DIR = r"C:\Jarvis_System"
MEMORY_DIR = os.path.join(BASE_DIR, "memory")
MEMORY_FILE = os.path.join(MEMORY_DIR, "people_memory.json")
ARCHIVE_FILE = os.path.join(MEMORY_DIR, "people_memory_archive.json")

MODEL = "qwen2.5:14b"
OLLAMA_URL = "http://localhost:11434/api/generate"


def now_iso():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def today_str():
    return datetime.now().strftime("%Y-%m-%d")


def default_memory():
    return {
        "people": {},
        "facts": [],
        "media_library": {
            "music": [],
            "series": [],
            "games": [],
            "other": []
        },
        "group_style": {
            "summary": (
                "Lockere Runde beim Chillen und Zocken mit häufigen Scherzen, "
                "Übertreibungen und Sprüchen. Absurde oder überzogene Behauptungen "
                "sind im Zweifel Spaß und keine Fakten."
            ),
            "joke_patterns": [
                "Physikalisch unmögliche oder stark übertriebene Aussagen (z. B. senkrecht an der Wand schlafen)",
                "Überzogene Zocker- oder Alltags-Sprüche ohne realistischen Anker"
            ]
        }
    }


def default_archive():
    return {
        "archived_facts": []
    }


def load_memory():
    os.makedirs(MEMORY_DIR, exist_ok=True)
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                base = default_memory()
                base.update(data)
                base.setdefault("people", {})
                base.setdefault("facts", [])
                base.setdefault("media_library", default_memory()["media_library"])
                base.setdefault("group_style", default_memory()["group_style"])
                for k, v in default_memory()["media_library"].items():
                    base["media_library"].setdefault(k, list(v))
                return base
        except Exception:
            pass
    return default_memory()


def save_memory(data):
    os.makedirs(MEMORY_DIR, exist_ok=True)
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_archive():
    os.makedirs(MEMORY_DIR, exist_ok=True)
    if os.path.exists(ARCHIVE_FILE):
        try:
            with open(ARCHIVE_FILE, "r", encoding="utf-8") as f:
                arch = json.load(f)
                arch.setdefault("archived_facts", [])
                return arch
        except Exception:
            pass
    return default_archive()


def save_archive(arch):
    os.makedirs(MEMORY_DIR, exist_ok=True)
    with open(ARCHIVE_FILE, "w", encoding="utf-8") as f:
        json.dump(arch, f, indent=2, ensure_ascii=False)


def call_ollama_json(prompt, timeout=90):
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json"
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
            return json.loads(raw.get("response", "{}"))
    except Exception as e:
        print(f"  [Ollama-Fehler] {e}")
        return None


def next_id(prefix, existing_ids):
    nums = []
    for item_id in existing_ids:
        if isinstance(item_id, str) and item_id.startswith(prefix + "_"):
            tail = item_id[len(prefix) + 1:]
            if tail.isdigit():
                nums.append(int(tail))
    nxt = (max(nums) + 1) if nums else 1
    return f"{prefix}_{nxt:03d}"


def upsert_person(memory, name, description="", aliases=None, relations=None, voice_id=None):
    aliases = aliases or []
    relations = relations or []
    name_low = (name or "").strip().lower()

    for pid, person in memory["people"].items():
        all_names = [person.get("name", "").lower()] + [a.lower() for a in person.get("aliases", [])]
        if name_low and name_low in all_names:
            if description and not person.get("description"):
                person["description"] = description
            for al in aliases:
                if al and al not in person.setdefault("aliases", []):
                    person["aliases"].append(al)
            for rel in relations:
                if rel not in person.setdefault("relations", []):
                    person["relations"].append(rel)
            if voice_id and not person.get("voice_id"):
                person["voice_id"] = voice_id
            person["updated_at"] = now_iso()
            return pid

    pid = next_id("person", memory["people"].keys())
    memory["people"][pid] = {
        "id": pid,
        "name": name.strip(),
        "aliases": list(dict.fromkeys([a.strip() for a in aliases if a and a.strip()])),
        "voice_id": voice_id,
        "description": (description or "").strip(),
        "relations": relations,
        "profile_summary": (description or "").strip(),
        "created_at": now_iso(),
        "updated_at": now_iso()
    }
    return pid


def resolve_person_id(memory, name_or_alias):
    if not name_or_alias:
        return None
    target = name_or_alias.strip().lower()
    for pid, person in memory["people"].items():
        candidates = [person.get("name", "").lower()] + [a.lower() for a in person.get("aliases", [])]
        if target in candidates:
            return pid
    for pid, person in memory["people"].items():
        if len(target) >= 3 and target in person.get("name", "").lower():
            return pid
    return None


def get_active_facts_for_person(memory, person_id):
    return [
        f for f in memory["facts"]
        if f.get("status") == "active"
        and (f.get("subject_id") == person_id or person_id in f.get("related_ids", []))
    ]


def compact_people_list(memory):
    out = []
    for pid, p in memory["people"].items():
        out.append({
            "id": pid,
            "name": p.get("name"),
            "aliases": p.get("aliases", []),
            "description": p.get("description", ""),
            "relations": p.get("relations", [])
        })
    return out


def refresh_person_profile(memory, person_id):
    person = memory["people"].get(person_id)
    if not person:
        return

    active_facts = [
        f for f in memory["facts"]
        if f.get("status") == "active" and f.get("subject_id") == person_id
    ]
    related_facts = [
        f for f in memory["facts"]
        if f.get("status") == "active"
        and f.get("subject_id") != person_id
        and person_id in f.get("related_ids", [])
    ]

    prompt = (
        "Du erstellst und aktualisierst ein klares, sachliches Personenprofil für ein lokales Gedächtnissystem.\n"
        "Nutze NUR die übergebenen Daten und erfinde nichts dazu.\n"
        "Ignoriere vertrauliche/geheime Details (sensitivity == 'secret') im öffentlichen Kurzprofil, außer es ist nur ein neutraler Hinweis.\n\n"
        f"Person: {json.dumps({'name': person.get('name'), 'description': person.get('description'), 'relations': person.get('relations')}, ensure_ascii=False)}\n"
        f"Aktive Fakten über die Person: {json.dumps([{'fact': f['fact'], 'relevance': f['relevance'], 'category': f['category']} for f in active_facts], ensure_ascii=False)}\n"
        f"Verknüpfte Fakten mit Bezug zur Person: {json.dumps([{'fact': f['fact'], 'relevance': f['relevance']} for f in related_facts], ensure_ascii=False)}\n\n"
        "Schreibe eine kompakte Profil-Zusammenfassung (3 bis 6 Sätze) mit Überblick, wichtigen Eigenschaften/Plänen und Beziehungen.\n"
        'Antworte NUR mit JSON: {"profile_summary": "..."}'
    )
    res = call_ollama_json(prompt)
    if res and res.get("profile_summary"):
        person["profile_summary"] = res["profile_summary"].strip()
        person["updated_at"] = now_iso()


def apply_person_correction(memory, person_id, correction_text):
    """Aktualisiert Beschreibung, passende Fakten und Profil einer Person gezielt."""
    person = memory["people"].get(person_id)
    if not person:
        return {"updated": False}

    active_facts = [
        f for f in memory["facts"]
        if f.get("status") == "active"
        and (f.get("subject_id") == person_id or person_id in f.get("related_ids", []))
    ]
    people_ctx = compact_people_list(memory)

    prompt = (
        "Du aktualisierst bestehende Daten zu einer Person aufgrund einer Korrektur des Nutzers.\n"
        "Nutze NUR Fakten aus der Korrektur und den bestehenden Daten – erfinde nichts.\n"
        "Wenn der Nutzer sagt 'nicht mit X sondern mit Y', entferne/ersetze die falsche Zuordnung zu X und setze Y.\n\n"
        f"Bekannte Personen: {json.dumps(people_ctx, ensure_ascii=False)}\n"
        f"Zielperson: {json.dumps({'id': person_id, 'name': person.get('name'), 'description': person.get('description')}, ensure_ascii=False)}\n"
        f"Aktive Fakten mit Bezug zur Person: {json.dumps([{'id': f['id'], 'fact': f['fact'], 'relevance': f['relevance'], 'sensitivity': f['sensitivity']} for f in active_facts], ensure_ascii=False)}\n"
        f"Korrektur-Anweisung: {correction_text}\n\n"
        "Antworte NUR mit JSON:\n"
        "{\n"
        '  "new_description": "aktualisierte Kurzbeschreibung oder leer",\n'
        '  "superseded_fact_ids": ["fact_id_die_nicht_mehr_stimmen"],\n'
        '  "replacement_facts": [\n'
        "    {\n"
        '      "fact": "korrigierter Fakt",\n'
        '      "related_names": ["andere beteiligte Namen"],\n'
        '      "category": "alltag|arbeit|beziehung|hobby|plan|sonstiges",\n'
        '      "relevance": 3,\n'
        '      "sensitivity": "normal|private|secret"\n'
        "    }\n"
        "  ]\n"
        "}"
    )
    res = call_ollama_json(prompt)
    if not res:
        return {"updated": False}

    new_desc = (res.get("new_description") or "").strip()
    if new_desc:
        person["description"] = new_desc

    superseded_ids = set(res.get("superseded_fact_ids") or [])
    existing_fact_ids = [f.get("id") for f in memory["facts"]]
    added_ids = []

    for item in res.get("replacement_facts") or []:
        fact_text = (item.get("fact") or "").strip()
        if not fact_text:
            continue
        related_ids = []
        for r_name in item.get("related_names") or []:
            r_id = resolve_person_id(memory, r_name)
            if r_id and r_id != person_id and r_id not in related_ids:
                related_ids.append(r_id)

        fid = next_id("fact", existing_fact_ids)
        existing_fact_ids.append(fid)
        relevance = max(1, min(5, int(item.get("relevance", 2))))
        sensitivity = (item.get("sensitivity") or "normal").lower().strip()
        if sensitivity not in ("normal", "private", "secret"):
            sensitivity = "normal"

        memory["facts"].append({
            "id": fid,
            "subject_id": person_id,
            "related_ids": related_ids,
            "speaker": "Ich",
            "category": (item.get("category") or "sonstiges").strip(),
            "fact": fact_text,
            "relevance": relevance,
            "sensitivity": sensitivity,
            "status": "active",
            "review_reason": "",
            "notify": False,
            "created_at": today_str(),
            "updated_at": now_iso(),
            "source": "korrektur_eingabe"
        })
        added_ids.append(fid)

    for f in memory["facts"]:
        if f.get("id") in superseded_ids and f.get("status") == "active":
            f["status"] = "superseded"
            if added_ids:
                f["superseded_by"] = added_ids[0]
            f["updated_at"] = now_iso()

    person["updated_at"] = now_iso()
    refresh_person_profile(memory, person_id)
    save_memory(memory)
    return {
        "updated": True,
        "new_description": new_desc,
        "superseded_ids": list(superseded_ids),
        "added_ids": added_ids
    }


def add_media_entry(memory, category, title, meta=None, source_agent="manual"):
    """Schnittstelle für künftige Musik-/Serien-/Medien-Agenten."""
    bucket = category if category in memory["media_library"] else "other"
    entry = {
        "title": title.strip(),
        "meta": meta or {},
        "source_agent": source_agent,
        "added_at": now_iso()
    }
    memory["media_library"][bucket].append(entry)
    save_memory(memory)
    return entry


def ingest_conversation_chunk(memory, speaker_name, lines, source="gespraech_runde"):
    formatted_lines = []
    for entry in lines:
        if isinstance(entry, (list, tuple)) and len(entry) == 2:
            formatted_lines.append(f"{entry[0]}: {entry[1]}")
        else:
            formatted_lines.append(str(entry))
    transcript_block = "\n".join(formatted_lines)

    people_ctx = compact_people_list(memory)
    known_ids = {p["id"] for p in people_ctx}

    active_ctx = []
    for pid in known_ids:
        for f in get_active_facts_for_person(memory, pid):
            active_ctx.append({
                "id": f["id"],
                "subject_id": f["subject_id"],
                "related_ids": f.get("related_ids", []),
                "fact": f["fact"],
                "relevance": f["relevance"],
                "sensitivity": f["sensitivity"]
            })

    prompt = (
        "Du bist das Gedächtnis-Modul von Jarvis. Analysiere den folgenden Gesprächsabschnitt.\n"
        "WICHTIGE REGELN (Common Sense, Ansprache & Gesprächskultur):\n"
        "1. Scherze, Übertreibungen, Sarkasmus, Zocker-Sprüche oder physikalisch/alltäglich absurde Aussagen "
        "(z. B. jemand schläft senkrecht an der Wand weil der Flur eng ist) sind KEINE Fakten. Setze is_joke=true und extrahiere sie NICHT als Fakt.\n"
        "2. Lob, Feedback, Bewertungen oder direkte Ansprachen an Jarvis/das System (z. B. 'gute arbeit bis jetzt', "
        "'das klappt gut', 'danke', 'passt') sind KEINE Fakten über Personen. Extrahiere dafür KEINEN Fakt.\n"
        "3. Trenne sauber zwischen Sprecher (wer sagt es) und betroffener Person (wem passiert es / um wen geht es). "
        "Ein Fakt über 'Ich' entsteht nur bei echten Aussagen über deine Person, deinen Alltag, deine Pläne oder deinen Zustand – "
        "niemals aus Reaktionen oder Lob an Jarvis.\n"
        "4. Wenn eine Person in den bekannten Personen nicht auftaucht, darfst du sie mit new_person_name anlegen, "
        "aber wenn der Name unklar/unsicher ist, setze needs_review=true.\n"
        "5. Relevanz (1 bis 5): 1=Beiläufig/Alltagskram, 2=Gewohnheit/Hobby, 3=Merkenswert/Plan, 4=Wichtig/Veränderung, 5=Sehr wichtig/Sensibel.\n"
        "6. Vertraulichkeit (sensitivity): 'normal', 'private' (unter vier Augen / persönlich) oder 'secret' (geheim / nicht weitergeben).\n"
        "7. Wenn ein neuer Fakt einen bestehenden aktiven Fakt ersetzt oder aktualisiert, gib in 'supersedes_fact_id' dessen ID an.\n"
        "8. Bei Unsicherheit (unklare Zuordnung, Scherz-Grenze, heikles Thema) setze needs_review=true, damit der Nutzer kurz sein OK geben kann.\n"
        "9. 'notify': true nur bei wichtiger Info (relevance >= 4) oder klarer Änderung/Erinnerung, die nicht 'secret' ist.\n\n"
        f"Gruppen-Stil: {json.dumps(memory.get('group_style', {}), ensure_ascii=False)}\n"
        f"Aktueller Sprecher: {speaker_name}\n"
        f"Bekannte Personen: {json.dumps(people_ctx, ensure_ascii=False)}\n"
        f"Aktive Fakten (Auszug): {json.dumps(active_ctx[:40], ensure_ascii=False)}\n\n"
        f"Gesprächsabschnitt:\n{transcript_block}\n\n"
        "Antworte NUR mit JSON in diesem Format:\n"
        "{\n"
        '  "detected_jokes": ["kurze Beschreibung falls ein Scherz erkannt wurde"],\n'
        '  "learned_style_hint": "optionaler kurzer Hinweis für den Gruppenstil oder leer",\n'
        '  "new_relations": [{"from_person": "Name", "to_person": "Name", "type": "Beziehung"}],\n'
        '  "extracted_facts": [\n'
        "    {\n"
        '      "subject_name": "Name der betroffenen Person",\n'
        '      "new_person_description": "kurze Beschreibung falls neue Person",\n'
        '      "related_names": ["andere beteiligte Namen"],\n'
        '      "category": "alltag|arbeit|beziehung|hobby|plan|sonstiges",\n'
        '      "fact": "klar formulierter Fakt",\n'
        '      "relevance": 3,\n'
        '      "sensitivity": "normal|private|secret",\n'
        '      "supersedes_fact_id": null,\n'
        '      "needs_review": false,\n'
        '      "review_reason": "",\n'
        '      "notify": false\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    result = call_ollama_json(prompt)
    if not result:
        return {"added_facts": [], "jokes": []}

    jokes = result.get("detected_jokes") or []
    for j in jokes:
        print(f"  [Common Sense / Scherz erkannt] {j} -> nicht als Fakt gespeichert.")

    style_hint = (result.get("learned_style_hint") or "").strip()
    if style_hint:
        patterns = memory["group_style"].setdefault("joke_patterns", [])
        if style_hint not in patterns:
            patterns.append(style_hint)

    for rel in result.get("new_relations") or []:
        p_from = resolve_person_id(memory, rel.get("from_person", ""))
        p_to = resolve_person_id(memory, rel.get("to_person", ""))
        rel_type = (rel.get("type") or "verknüpft").strip()
        if p_from and p_to and p_from != p_to:
            entry = {"target_id": p_to, "type": rel_type}
            if entry not in memory["people"][p_from].setdefault("relations", []):
                memory["people"][p_from]["relations"].append(entry)

    added_facts = []
    touched_people = set()
    existing_fact_ids = [f.get("id") for f in memory["facts"]]

    for item in result.get("extracted_facts") or []:
        fact_text = (item.get("fact") or "").strip()
        if not fact_text:
            continue

        subj_name = (item.get("subject_name") or speaker_name or "Unbekannt").strip()
        subj_id = resolve_person_id(memory, subj_name)
        needs_review = bool(item.get("needs_review", False))
        review_reason = (item.get("review_reason") or "").strip()

        if not subj_id:
            subj_id = upsert_person(
                memory,
                name=subj_name,
                description=item.get("new_person_description") or f"Erwähnt im Gespräch ({source})"
            )
            needs_review = True
            if not review_reason:
                review_reason = f"Neue Person '{subj_name}' automatisch angelegt – bitte kurz prüfen."

        related_ids = []
        for r_name in item.get("related_names") or []:
            r_id = resolve_person_id(memory, r_name)
            if r_id and r_id != subj_id and r_id not in related_ids:
                related_ids.append(r_id)

        relevance = int(item.get("relevance", 2))
        relevance = max(1, min(5, relevance))

        sensitivity = (item.get("sensitivity") or "normal").lower().strip()
        if sensitivity not in ("normal", "private", "secret"):
            sensitivity = "normal"

        status = "needs_review" if needs_review else "active"
        fid = next_id("fact", existing_fact_ids)
        existing_fact_ids.append(fid)

        superseded_id = item.get("supersedes_fact_id")
        if superseded_id and status == "active":
            for old_f in memory["facts"]:
                if old_f.get("id") == superseded_id and old_f.get("status") == "active":
                    old_f["status"] = "superseded"
                    old_f["superseded_by"] = fid
                    old_f["updated_at"] = now_iso()

        new_fact = {
            "id": fid,
            "subject_id": subj_id,
            "related_ids": related_ids,
            "speaker": speaker_name,
            "category": (item.get("category") or "sonstiges").strip(),
            "fact": fact_text,
            "relevance": relevance,
            "sensitivity": sensitivity,
            "status": status,
            "review_reason": review_reason,
            "notify": bool(item.get("notify", False)) and sensitivity != "secret",
            "created_at": today_str(),
            "updated_at": now_iso(),
            "source": source
        }
        memory["facts"].append(new_fact)
        added_facts.append(new_fact)

        touched_people.add(subj_id)
        touched_people.update(related_ids)

    for pid in touched_people:
        refresh_person_profile(memory, pid)

    save_memory(memory)
    return {"added_facts": added_facts, "jokes": jokes}


def review_fact(memory, fact_id, decision):
    touched = set()
    for f in memory["facts"]:
        if f.get("id") == fact_id:
            if decision == "approve":
                f["status"] = "active"
                f["review_reason"] = ""
            elif decision == "secret":
                f["status"] = "active"
                f["sensitivity"] = "secret"
                f["notify"] = False
                f["review_reason"] = ""
            elif decision == "reject":
                f["status"] = "rejected"
                f["review_reason"] = "Vom Nutzer verworfen"
            f["updated_at"] = now_iso()
            touched.add(f.get("subject_id"))
            touched.update(f.get("related_ids", []))
            break

    for pid in touched:
        if pid:
            refresh_person_profile(memory, pid)
    save_memory(memory)


def archive_old_superseded(memory, keep_latest_n=5):
    superseded = [f for f in memory["facts"] if f.get("status") == "superseded"]
    if len(superseded) <= keep_latest_n:
        return 0

    to_archive = superseded[:-keep_latest_n]
    archive_ids = {f.get("id") for f in to_archive}

    arch = load_archive()
    arch["archived_facts"].extend(to_archive)
    save_archive(arch)

    memory["facts"] = [f for f in memory["facts"] if f.get("id") not in archive_ids]
    save_memory(memory)
    return len(to_archive)


def print_pending_reviews(memory):
    pending = [f for f in memory["facts"] if f.get("status") == "needs_review"]
    print(f"\n=== Offene Freigaben (needs_review): {len(pending)} ===")
    for f in pending:
        subj = memory["people"].get(f["subject_id"], {}).get("name", f["subject_id"])
        print(f"  [{f['id']}] Person: {subj} | Rel: {f['relevance']}/5 | Sens: {f['sensitivity']}")
        print(f"      Fakt: {f['fact']}")
        if f.get("review_reason"):
            print(f"      Grund: {f['review_reason']}")


def print_profiles(memory):
    print("\n=== Personen-Profile ===")
    for pid, p in memory["people"].items():
        print(f"\n• {p['name']} ({pid})")
        print(f"  Profil: {p.get('profile_summary') or '-'}")