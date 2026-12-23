import os
import random

BASE_DIR = r"C:\Jarvis_System"

MUSIC_DIRS = [
    os.path.join(BASE_DIR, "media", "musik"),
    os.path.join(os.path.expanduser("~"), "Music"),
    os.path.join(BASE_DIR, "music")
]

AUDIO_EXTS = (".mp3", ".wav", ".flac", ".m4a", ".ogg", ".wma")


def scan_tracks():
    tracks = []
    seen = set()
    for base_dir in MUSIC_DIRS:
        if not os.path.isdir(base_dir):
            continue
        for root, _, files in os.walk(base_dir):
            for fname in files:
                if fname.startswith("__") or not fname.lower().endswith(AUDIO_EXTS):
                    continue
                full_path = os.path.join(root, fname)
                norm = os.path.normpath(full_path).lower()
                if norm not in seen:
                    seen.add(norm)
                    tracks.append(full_path)
    return tracks


def play_music(query=""):
    tracks = scan_tracks()
    if not tracks:
        checked = ", ".join(MUSIC_DIRS)
        return (
            False,
            f"Ich habe noch keine Musikdateien gefunden. Sag mir gern: 'Aktualisier meine Spotify-Bibliothek' oder leg Tracks in: {checked}"
        )

    query_clean = (query or "").strip().lower()
    chosen = None

    if query_clean:
        matches = [
            t for t in tracks
            if query_clean in os.path.basename(t).lower() or query_clean in t.lower()
        ]
        if not matches:
            return False, f"Ich habe keinen Track zu '{query}' in deiner sortierten Musikbibliothek gefunden."
        chosen = random.choice(matches)
    else:
        chosen = random.choice(tracks)

    try:
        os.startfile(chosen)
        title = os.path.splitext(os.path.basename(chosen))[0]
        return True, f"Starte jetzt: {title}"
    except Exception as err:
        return False, f"Konnte die Datei nicht starten ({err})."