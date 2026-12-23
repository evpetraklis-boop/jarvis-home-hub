# Vize-Chef & Multi-Agent-Router (Entwurf)

## Rollen
- **Jarvis (Chef / Core Hub):** Gesamtstatus, Freigaben, strikte Trennung von `vault/`.
- **Vize-Chef (Voice/Command-Router):** Nimmt Sprache/Text an, liest freigegebene Doku/Notizen, erzeugt strukturierte Tasks (`pending` / `awaiting_approval`). Schreibt **nicht** direkt in fremde Libraries.
- **Fach-Agenten (Worker):** Schreiben nur in ihren eigenen Scope (`notes_agent`, `media_agent`, `voice_agent`).

## Ampelsystem
- **Grün (Auto-OK):** Nur Lesen (Status, Suche, Zusammenfassung).
- **Gelb (Entwurf / Queue):** Neue Notiz in `data/notes/` oder Task in `agent_tasks` anlegen.
- **Rot (Immer Freigabe):** Überschreiben, Verschieben, Löschen, Systembefehle, alles mit `vault/`.
