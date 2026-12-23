import os, json, re

BASE_DIR = r"C:\Jarvis_System"
MUSIC_DIR = os.path.join(BASE_DIR, "media", "musik")
PLAYLISTS_DIR = os.path.join(BASE_DIR, "media", "playlists")
MEMORY_DIR = os.path.join(BASE_DIR, "memory")
CATALOG_FILE = os.path.join(MEMORY_DIR, "spotify_catalog.json")

PARTY_KEYWORDS = [
    "party", "dance", "club", "hip hop", "hiphop", "trap",
    "electronic", "house", "pop", "remix", "upbeat", "summer"
]

def norm(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())

def clean_filename(name):
    cleaned = re.sub(r'[\\/:*?"<>|]+', "", name or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned or "Playlist"

def index_local_music():
    files = []
    if not os.path.exists(MUSIC_DIR):
        return files
    for root, _, fns in os.walk(MUSIC_DIR):
        for fn in fns:
            if fn.startswith("__") or not fn.lower().endswith((".mp3", ".flac", ".m4a", ".ogg", ".wav")):
                continue
            full_path = os.path.join(root, fn)
            files.append({
                "path": full_path,
                "norm_full": norm(full_path),
                "norm_stem": norm(os.path.splitext(fn)[0])
            })
    return files

def find_local_match(artist, title, local_files):
    a_norm = norm(artist)
    t_norm = norm(title)
    if not t_norm:
        return None
    for f in local_files:
        if t_norm in f["norm_full"] and (not a_norm or a_norm in f["norm_full"] or any(part in f["norm_full"] for part in re.split(r"[^a-z0-9]+", (artist or "").lower()) if len(part) > 2)):
            return f["path"]
    return None

def write_m3u(playlist_name, paths):
    os.makedirs(PLAYLISTS_DIR, exist_ok=True)
    safe_name = clean_filename(playlist_name)
    out_path = os.path.join(PLAYLISTS_DIR, f"{safe_name}.m3u")
    unique_paths = list(dict.fromkeys(paths))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for p in unique_paths:
            f.write(p + "\n")
    return out_path, len(unique_paths)

def build_playlists():
    if not os.path.exists(CATALOG_FILE):
        print("[Playlist-Builder] Keine spotify_catalog.json gefunden. Bitte zuerst spotify_sync.py starten.")
        return

    with open(CATALOG_FILE, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    tracks = catalog.get("tracks", [])
    local_files = index_local_music()
    print(f"[Playlist-Builder] {len(local_files)} lokale Audio-Dateien indexiert.")

    # 1. Playlists direkt aus erkannten Spotify-Quellen (z. B. Jahresrückblicke / Top-Songs)
    source_groups = {}
    party_matches = []

    for tr in tracks:
        artist = tr.get("artist", "")
        title = tr.get("title", "")
        album = tr.get("album", "")
        sources = tr.get("sources", [])
        local_path = find_local_match(artist, title, local_files)
        if not local_path:
            continue

        for src in sources:
            if src.startswith("Playlist: "):
                pl_title = src.replace("Playlist: ", "", 1).strip()
                source_groups.setdefault(pl_title, []).append(local_path)

        haystack = f"{artist} {title} {album} {' '.join(sources)}".lower()
        if any(kw in haystack for kw in PARTY_KEYWORDS):
            party_matches.append(local_path)

    for pl_name, paths in source_groups.items():
        out_path, count = write_m3u(pl_name, paths)
        print(f"  [Playlist erstellt] {out_path} ({count} lokale Songs)")

    if party_matches:
        out_path, count = write_m3u("Party Mix (Lokal)", party_matches)
        print(f"  [Playlist erstellt] {out_path} ({count} lokale Songs)")
    else:
        print("  [Party Mix] Noch keine passenden lokalen Songs für Party-Keywords gefunden.")

if __name__ == "__main__":
    build_playlists()