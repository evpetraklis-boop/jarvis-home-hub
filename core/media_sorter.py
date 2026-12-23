import os, json, shutil, urllib.request, urllib.parse
from mutagen import File as MutagenFile
from mutagen.easyid3 import EasyID3

MUSIC_DIR = r"C:\Jarvis_System\media\musik"
EXTS = (".mp3", ".flac", ".m4a", ".ogg", ".wav")
MODEL = "qwen2.5:14b"

# Sonderfaelle, die nicht mit Unterstrich verunstaltet werden sollen
SPECIAL_NAMES = {
    "ac/dc": "ACDC",
    "ac_dc": "ACDC",
}

def clean(name):
    low = (name or "").strip().lower()
    if low in SPECIAL_NAMES:
        return SPECIAL_NAMES[low]
    forbidden = '<>:"/\\|?*'
    for ch in forbidden:
        name = name.replace(ch, "_")
    return name.strip(" .") or "Unbekannt"

def ask_ai_metadata(filename, raw_artist, raw_title, raw_album):
    prompt = f"""Analysiere diese Musikdatei und gib die echten, offiziellen Metadaten zurueck.
Dateiname: {filename}
Bisheriger Interpret-Tag: {raw_artist}
Bisheriger Titel-Tag: {raw_title}
Bisheriger Album-Tag: {raw_album}

Regeln:
- Bereinige YouTube-Kanalnamen (z.B. 'amymcdonaldVEVO' -> 'Amy Macdonald', 'Topic'-Kanaele -> echter Kuenstler).
- Bei Bands wie AC/DC nutze 'ACDC' (ohne Schraegstrich oder Unterstrich, damit Ordner sauber bleiben).
- Wenn du den Song kennst, nenne das echte Studio-Album. Wenn du das Album nicht sicher weisst, nutze 'Singles'.
- Antworte NUR mit validem JSON in genau diesem Format:
{{"artist": "Echter Kuenstler", "title": "Sauberer Songtitel", "album": "Album oder Singles"}}"""

    try:
        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=json.dumps({
                "model": MODEL,
                "prompt": prompt,
                "stream": False,
                "format": "json"
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(r.read().decode("utf-8"))["response"]
            data = json.loads(res)
            artist = (data.get("artist") or "").strip() or raw_artist or "Unbekannt"
            title = (data.get("title") or "").strip() or raw_title or os.path.splitext(filename)[0]
            album = (data.get("album") or "").strip() or raw_album or "Singles"
            return artist, title, album
    except Exception:
        fallback_artist = raw_artist or (filename.split(" - ", 1)[0] if " - " in filename else "Unbekannt")
        fallback_title = raw_title or os.path.splitext(filename)[0]
        return fallback_artist, fallback_title, raw_album or "Singles"

def extract_cover(audio, target_folder):
    cp = os.path.join(target_folder, "cover.jpg")
    if os.path.exists(cp):
        return True
    if hasattr(audio, "tags") and audio.tags:
        for k, v in audio.tags.items():
            if k.startswith("APIC") and hasattr(v, "data"):
                with open(cp, "wb") as f:
                    f.write(v.data)
                return True
    if hasattr(audio, "pictures") and audio.pictures:
        with open(cp, "wb") as f:
            f.write(audio.pictures[0].data)
        return True
    return False

def download_cover_fallback(artist, title, target_folder):
    cp = os.path.join(target_folder, "cover.jpg")
    if os.path.exists(cp) or artist == "Unbekannt":
        return
    try:
        q = urllib.parse.quote(f"{artist} {title}")
        url = f"https://itunes.apple.com/search?term={q}&entity=song&limit=1"
        with urllib.request.urlopen(url, timeout=8) as r:
            items = json.loads(r.read().decode("utf-8")).get("results", [])
            if items and items[0].get("artworkUrl100"):
                art_url = items[0]["artworkUrl100"].replace("100x100bb", "600x600bb")
                urllib.request.urlretrieve(art_url, cp)
    except Exception:
        pass

def sort_music():
    moved = 0
    for fname in os.listdir(MUSIC_DIR):
        fpath = os.path.join(MUSIC_DIR, fname)
        if not os.path.isfile(fpath) or not fname.lower().endswith(EXTS):
            continue

        raw_artist, raw_title, raw_album = "", "", ""
        audio = MutagenFile(fpath, easy=True)
        if audio and audio.tags:
            raw_artist = audio.tags.get("artist", [""])[0]
            raw_title = audio.tags.get("title", [""])[0]
            raw_album = audio.tags.get("album", [""])[0]

        artist, title, album = ask_ai_metadata(fname, raw_artist, raw_title, raw_album)

        clean_artist = clean(artist)
        clean_title = clean(title)
        clean_album = clean(album)

        if fname.lower().endswith(".mp3"):
            try:
                tags = EasyID3(fpath)
            except Exception:
                tags = EasyID3()
            tags["artist"] = clean_artist
            tags["title"] = clean_title
            tags["album"] = clean_album
            tags.save(fpath)

        dest_dir = os.path.join(MUSIC_DIR, clean_artist, clean_album)
        os.makedirs(dest_dir, exist_ok=True)

        # Zuerst iTunes-Cover versuchen, sonst eingebettetes Bild aus Datei
        download_cover_fallback(clean_artist, clean_title, dest_dir)
        if not os.path.exists(os.path.join(dest_dir, "cover.jpg")):
            raw_audio = MutagenFile(fpath)
            if raw_audio:
                extract_cover(raw_audio, dest_dir)

        ext = os.path.splitext(fname)[1]
        new_fname = f"{clean_artist} - {clean_title}{ext}"
        shutil.move(fpath, os.path.join(dest_dir, new_fname))
        print(f"[KI-Sortierer] {fname} -> {clean_artist} / {clean_album} / {new_fname}")
        moved += 1
    return moved

if __name__ == "__main__":
    c = sort_music()
    print(f"[Musik-Sortierer] {c} Track(s) intelligent sortiert.")