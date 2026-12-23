# JARVIS // Local Home Hub

Lokaler Heim-Assistent auf Windows (`C:\Jarvis_System`) mit FastAPI, SQLite, `faster-whisper`, lokalen Stimmprofilen und Ollama.

## Aktueller Stand
- Transkription + automatischer Zuschnitt (`_rel.wav`)
- Lokale Stimmerkennung (`voice_id.py`) + Ollama-Einordnung (`classifier.py`)
- Web-HUD / PWA mit Passiv-Mithören-Toggle

## Nächste Phasen
1. SQL-Schema & Multi-Sample-Stimmprofile (Original vs. Cut)
2. NAS-Anbindung & getrennter Vault
3. Agenten-Workflows mit Dry-Run & Bestätigung
