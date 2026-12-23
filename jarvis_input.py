import os
import sys
import json

BASE_DIR = r"C:\Jarvis_System"
CORE_DIR = os.path.join(BASE_DIR, "core")
if CORE_DIR not in sys.path:
    sys.path.insert(0, CORE_DIR)

import memory_engine as mem_eng
import media_player
import spotify_sync


def show_person_details(memory, target):
    pid = mem_eng.resolve_person_id(memory, target)
    if not pid:
        print(f"  Ich habe niemanden namens '{target}' im Gedächtnis gefunden.")
        return
    p = memory["people"][pid]
    print(f"\n• {p['name']} ({pid})")
    if p.get("description"):
        print(f"  Beschreibung: {p['description']}")
    if p.get("relations"):
        rel_labels = []
        for r in p["relations"]:
            t_name = memory["people"].get(r.get("target_id"), {}).get("name", r.get("target_id"))
            rel_labels.append(f"{r.get('type', 'verknüpft')} -> {t_name}")
        print(f"  Beziehungen: {', '.join(rel_labels)}")
    print(f"  Profil: {p.get('profile_summary') or '-'}")
    active_facts = mem_eng.get_active_facts_for_person(memory, pid)
    if active_facts:
        print("  Aktive Fakten:")
        for f in active_facts:
            print(f"    - [{f['id']}] (Rel {f['relevance']}/5, {f['sensitivity']}) {f['fact']}")
    print()


def list_all_people(memory):
    if not memory.get("people"):
        print("  Es sind noch keine Personen angelegt.")
        return
    print("\n=== Bekannte Personen ===")
    for pid, p in memory["people"].items():
        desc = f" – {p['description']}" if p.get("description") else ""
        print(f"  • {p['name']} ({pid}){desc}")
    print()


def classify_user_intent(message, current_speaker, memory, last_review_ids, last_person_id):
    people_summary = [
        {"id": pid, "name": p.get("name"), "aliases": p.get("aliases", [])}
        for pid, p in memory.get("people", {}).items()
    ]
    pending_summary = [
        {
            "id": f["id"],
            "person": memory.get("people", {}).get(f["subject_id"], {}).get("name", f["subject_id"]),
            "fact": f["fact"],
            "reason": f.get("review_reason", "")
        }
        for f in memory.get("facts", []) if f.get("status") == "needs_review"
    ]
    last_person_name = memory.get("people", {}).get(last_person_id, {}).get("name", "") if last_person_id else ""

    prompt = (
        "Du bist der Sprach-/Intent-Router für Jarvis. Der Nutzer schreibt locker und natürlich.\n"
        "WICHTIG: Der Nutzer interagiert als Hauptnutzer ('Ich'). Setze 'speaker_override' NUR dann, "
        "wenn der Nutzer explizit den aktiven Sprecher wechselt (z. B. 'jetzt redet Lukas' oder 'Sprecher ist Anna').\n"
        "WICHTIG: Bitten, Befehle oder Fragen an Jarvis ('spiel musik', 'schau dir meine spotify musik an und aktualisier meine bibliothek', 'was kannst du') "
        "sind NIEMALS 'chat_or_fact', sondern ein Aktions-Intent oder 'talk_to_jarvis'!\n\n"
        "Entscheide, was der Nutzer möchte:\n"
        "- 'sync_spotify': Nutzer möchte seine Spotify-Musik prüfen, mit der lokalen Bibliothek abgleichen, neue Songs suchen/prüfen/laden und die Bibliothek aktualisieren (z. B. 'schau dir meine spotify musik an und aktualisier meine bibliothek', 'spotify sync', 'lade neue songs').\n"
        "- 'play_music': Nutzer möchte Musik abspielen oder fragt, ob Jarvis Musik abspielen kann (z. B. 'spiel musik', 'mach mal [Song/Artist] an'). Setze 'music_query' auf gewünschten Song/Künstler oder leer für zufällige Musik.\n"
        "- 'correct_person': Nutzer möchte eine bestehende Info, Beschreibung oder einen Fakt zu einer Person korrigieren/anpassen.\n"
        "- 'add_person': Nutzer möchte eine neue Person anlegen oder Grunddaten/Beziehung zu einer Person setzen.\n"
        "- 'query_person': Nutzer fragt, was über eine bestimmte Person bekannt ist / wie ihr Profil aussieht.\n"
        "- 'list_people': Nutzer fragt nach einer Übersicht aller bekannten Personen.\n"
        "- 'show_reviews': Nutzer möchte offene Freigaben / unklare Punkte sehen.\n"
        "- 'review_action': Nutzer bestätigt ('approve'), verwirft ('reject') oder markiert als geheim ('secret') offene Reviews.\n"
        "- 'talk_to_jarvis': Nutzer spricht direkt mit Jarvis, gibt Feedback/Lob, fragt nach Fähigkeiten oder chattet locker, ohne dass ein Personen-Fakt gespeichert werden soll.\n"
        "- 'chat_or_fact': Echte Aussage oder Info über den Nutzer oder andere Personen, die als Fakt ins Gedächtnis geprüft werden soll.\n\n"
        f"Aktueller Sprecher: {current_speaker}\n"
        f"Zuletzt betrachtete/erwähnte Person: {last_person_name}\n"
        f"Bekannte Personen: {json.dumps(people_summary, ensure_ascii=False)}\n"
        f"Offene Reviews: {json.dumps(pending_summary, ensure_ascii=False)}\n"
        f"Zuletzt gezeigte Review-IDs: {json.dumps(last_review_ids, ensure_ascii=False)}\n"
        f"Nutzer-Nachricht: {message}\n\n"
        "Antworte NUR mit JSON:\n"
        "{\n"
        '  "intent": "sync_spotify|play_music|correct_person|add_person|query_person|list_people|show_reviews|review_action|talk_to_jarvis|chat_or_fact",\n'
        '  "music_query": "",\n'
        '  "person_name": "",\n'
        '  "person_description": "",\n'
        '  "speaker_override": "",\n'
        '  "reviews": [{"fact_id": "fact_001", "decision": "approve|reject|secret"}],\n'
        '  "conversational_reply": "lockere, direkte Antwort im Stil von Jarvis"\n'
        "}"
    )
    return mem_eng.call_ollama_json(prompt, timeout=60) or {"intent": "chat_or_fact"}


def run_cli():
    print("=== Jarvis (natürliche Eingabe, Bibliothek & Aktionen aktiv) ===")
    print("Schreib einfach ganz normal, was du sagen, synchronisieren, abspielen, korrigieren oder wissen willst.")
    print("Optional: /sprecher Name | /help | /exit\n")

    current_speaker = "Ich"
    last_review_ids = []
    last_person_id = None

    while True:
        mem = mem_eng.load_memory()
        try:
            user_in = input(f"[{current_speaker}] > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nAlles klar, bis später!")
            break

        if not user_in:
            continue

        low = user_in.lower()
        if low in ("/exit", "beenden", "tschüss", "bis dann"):
            print("Alles klar, bis später!")
            break

        if low == "/help":
            print("  Du kannst einfach normal schreiben, z. B.:")
            print("  - 'Schau dir meine Spotify-Musik an und aktualisier meine Bibliothek'")
            print("  - 'Spiel Musik' oder 'Mach mal Snow Patrol an'")
            print("  - 'Leg Anna als Nachbarin an'")
            print("  - 'Lukas hat ab Montag Frühschicht'")
            print("  - 'Was weißt du über Lukas?'")
            print("  - 'Zeig mal was offen ist' / 'fact_001 passt'")
            print("  Kurzbefehle: /sprecher Name, /exit\n")
            continue

        if low.startswith("/sprecher "):
            current_speaker = user_in[10:].strip() or "Ich"
            print(f"  Sprecher ist jetzt: {current_speaker}")
            continue

        route = classify_user_intent(user_in, current_speaker, mem, last_review_ids, last_person_id)
        intent = route.get("intent", "chat_or_fact")

        if route.get("speaker_override"):
            current_speaker = route["speaker_override"].strip()
            print(f"  (Sprecher gewechselt auf: {current_speaker})")

        if intent == "sync_spotify":
            print("  Jarvis: Alles klar, ich verbinde mich mit Spotify, prüfe deine Bibliothek und hole fehlende Songs...")
            try:
                spotify_sync.sync_spotify()
                print("  Jarvis: Spotify-Abgleich und Sortierung sind durch.")
            except Exception as err:
                print(f"  Jarvis: Beim Spotify-Abgleich ist ein Fehler aufgetreten: {err}")
            continue

        if intent == "play_music":
            query = (route.get("music_query") or "").strip()
            ok, msg = media_player.play_music(query)
            print(f"  Jarvis: {msg}")
            continue

        if intent == "list_people":
            list_all_people(mem)
            continue

        if intent == "query_person":
            target = (route.get("person_name") or user_in).strip()
            pid = mem_eng.resolve_person_id(mem, target) or last_person_id
            if pid:
                last_person_id = pid
                show_person_details(mem, mem["people"][pid]["name"])
            else:
                show_person_details(mem, target)
            continue

        if intent == "add_person":
            name = (route.get("person_name") or "").strip()
            desc = (route.get("person_description") or "").strip()
            if not name:
                print("  Wie heißt die Person genau? Sag mir kurz Name und Rolle/Info.")
                continue
            pid = mem_eng.upsert_person(mem, name=name, description=desc)
            mem_eng.refresh_person_profile(mem, pid)
            mem_eng.save_memory(mem)
            last_person_id = pid
            print(f"  Alles klar, {name} ist drin ({pid}).")
            continue

        if intent == "correct_person":
            target = (route.get("person_name") or "").strip()
            pid = mem_eng.resolve_person_id(mem, target) or last_person_id
            if not pid:
                print("  Für welche Person soll ich das anpassen? Nenn kurz den Namen.")
                continue
            last_person_id = pid
            res_corr = mem_eng.apply_person_correction(mem, pid, user_in)
            p_name = mem["people"][pid]["name"]
            if res_corr.get("updated"):
                print(f"  Alles klar, hab die Daten und das Profil für {p_name} angepasst.")
            else:
                print(f"  Konnte die Korrektur für {p_name} gerade nicht sauber anwenden.")
            continue

        if intent == "show_reviews":
            pending = [f for f in mem.get("facts", []) if f.get("status") == "needs_review"]
            last_review_ids = [f["id"] for f in pending]
            mem_eng.print_pending_reviews(mem)
            continue

        if intent == "review_action":
            actions = route.get("reviews") or []
            done = 0
            for act in actions:
                fid = act.get("fact_id")
                dec = act.get("decision")
                if fid and dec in ("approve", "reject", "secret"):
                    mem_eng.review_fact(mem, fid, dec)
                    print(f"  -> {fid} auf '{dec}' gesetzt.")
                    done += 1
            if done == 0:
                print("  Konnte nicht eindeutig zuordnen, welchen Eintrag du meinst – nenn gern kurz die fact-ID.")
            continue

        if intent == "talk_to_jarvis":
            reply = (route.get("conversational_reply") or "").strip()
            print(f"  Jarvis: {reply or 'Läuft – sag Bescheid, wenn was anliegt.'}")
            continue

        res = mem_eng.ingest_conversation_chunk(
            mem,
            speaker_name=current_speaker,
            lines=[f"{current_speaker}: {user_in}"],
            source="natuerliche_eingabe"
        )
        added = res.get("added_facts", [])
        reply = (route.get("conversational_reply") or "").strip()

        if added:
            for f in added:
                subj = mem["people"].get(f["subject_id"], {}).get("name", f["subject_id"])
                last_person_id = f["subject_id"]
                print(f"  -> Notiert [{f['status']}] zu {subj}: {f['fact']} (Rel {f['relevance']}/5, {f['sensitivity']})")
        elif reply and not res.get("jokes"):
            print(f"  Jarvis: {reply}")
        elif not res.get("jokes"):
            print("  -> Hab ich gehört, aber nichts als eigenen Fakt abgespeichert.")


if __name__ == "__main__":
    run_cli()