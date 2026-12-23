# JARVIS – Roadmap

## Phase 1: Stabiles Fundament (Erledigt)
- [x] Ein-Klick-Start (`Start_Jarvis.bat`) & FastAPI-Hub
- [x] Transkription (`faster-whisper`) + automatischer Zuschnitt (`_rel.wav`)
- [x] Lokale Stimmerkennung (`voice_id.py`) + Ollama-Einordnung (`classifier.py`)
- [x] Glassmorphism-HUD / PWA mit Passiv-Mithören-Toggle
- [x] GitHub-Repo & `.gitignore`

## Phase 2: Multi-Sample-Stimmprofile & Original/Cut-Vergleich (Nächster Schritt)
- [ ] `audio_clips` um `original_file_path` und `cut_file_path` erweitern
- [ ] Neue Tabelle `voice_samples` (mehrere Embeddings pro Person statt nur Mittelwert)
- [ ] Neue Tabelle `speaker_segments` (Zeitstempel pro Sprecher-Anteil)
- [ ] HUD-Player: direkter Umschalter **Original vs. Zuschnitt**

## Phase 3: NAS-Storage & Getrennter Vault
- [ ] Feste NAS-Ordner (`inbox/`, `clips_raw/`, `clips_cut/`, `media/`, `vault/`) anbinden
- [ ] Vault-Tab mit PIN/Passwort-Sperre und strikter Trennung vom KI-Gedächtnis

## Phase 4: Agenten & Sprachbefehle
- [ ] Befehls-Router mit Dry-Run-Vorschau & Bestätigungs-Dialog
- [ ] `action_audit_log` für alle ausgeführten Aktionen
- [ ] Medien-/Wissens-Integrationen (Jellyfin, Navidrome, Kiwix-Wikipedia, Sunshine/Moonlight)

## Phase 5: Hardware-Erweiterung
- [ ] Dediziertes Raum-Mikrofon (Wi-Fi-PCB-Modul) als Always-On-Feed
- [ ] Lokale Kamera-Anbindung zur Personenerkennung
