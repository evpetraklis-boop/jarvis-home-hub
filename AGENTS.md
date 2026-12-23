# AGENTS.md – Regeln für KI-Agenten in JARVIS

## Projekt-Kontext
- Lokales Heim-OS / Home Hub auf Windows (`C:\Jarvis_System`).
- Stack: FastAPI, SQLite (`data/jarvis.db`), `faster-whisper` (`av<14`), NumPy, Ollama (`llama3.2`), PWA/Glassmorphism-HUD (`web/index.html`).

## Harte Sicherheits- & Datenschutzregeln
- **Niemals committen:** `data/audio_clips/`, `data/voiceprints/`, `data/*.db`, `.env`, Zertifikate (`*.pem`, `*.key`, `*.crt`).
- **Vault-Trennung:** Sensible Daten (Passwörter, Zugänge, Dokumente, Finanzen) dürfen niemals in Standard-LLM-Prompts oder `facts` geladen werden.
- **Keine destruktiven Aktionen ohne Bestätigung:** Löschungen, Datei-Verschiebungen auf dem NAS oder System-Eingriffe laufen immer über Dry-Run + Nutzerfreigabe.

## Entwicklungs-Workflow
- Arbeite immer auf einem eigenen Feature-Branch (`feat/...`, `fix/...`), nicht direkt auf `main`.
- Datenbank-Änderungen (`app/memory.py`) müssen **rückwärtskompatibel** per Migration (`ALTER TABLE` / `CREATE TABLE IF NOT EXISTS`) erfolgen – keine bestehenden Tabellen droppen.
- Pro Pull Request / Task nur **ein klar abgegrenzter Baustein**.
- Nach Änderungen an `app/` kurz prüfen, ob `python -m py_compile app/*.py` fehlerfrei durchläuft.
