import os, json, re, urllib.request, subprocess, sys
import spotipy
from spotipy.oauth2 import SpotifyOAuth

BASE_DIR = r"C:\Jarvis_System"
MUSIC_DIR = os.path.join(BASE_DIR, "media", "musik")
QUARANTINE_DIR = os.path.join(MUSIC_DIR, "_quarantaene")
MEMORY_DIR = os.path.join(BASE_DIR, "memory")
CATALOG_FILE = os.path.join(MEMORY_DIR, "spotify_catalog.json")
CACHE_FILE = os.path.join(MEMORY_DIR, ".spotify_cache")
SORTER_SCRIPT = os.path.join(BASE_DIR, "core", "media_sorter.py")

MODEL = "qwen2.5:14b"
DRY_RUN = False
MAX_TRACKS_PER_RUN = 20
INCLUDE_LIKED = True
INCLUDE_ALL_LIBRARY_PLAYLISTS = True
INCLUDE_RECENTLY_PLAYED = False
AUTO_AUDIT_ON_SYNC = True

SPOTIFY_CLIENT_ID = "57b34202508441b3a69f2062b3adb615"
SPOTIFY_CLIENT_SECRET = "2ae9d1314b5544eb9585321eb7880644"
SPOTIFY_REDIRECT_URI = "http://127.0.0.1:8888/callback"

BAD_WORDS = [
    "live", "concert", "tour", "karaoke", "instrumental",
    "sped up", "slowed", "nightcore", "8d", "cover",
    "tribute", "reaction", "tutorial", "mixtape"
]

AUDIO_EXTS = (".mp3", ".flac", ".m4a", ".ogg", ".wav")


def clean_filename(name):
    cleaned = re.sub(r'[\\/:*?"<>|]+', "", name or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned or "Unbekannter Song"


def clean_track_title(title):
    t = re.sub(r"\s*\((official\s*(music\s*)?video|audio|lyric\s*video|visualizer|hd|4k)\)", "", title or "", flags=re.IGNORECASE)
    t = re.sub(r"\s*\[(official\s*(music\s*)?video|audio|lyric\s*video|visualizer|hd|4k)\]", "", t, flags=re.IGNORECASE)
    return clean_filename(t)


def _norm_alnum(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def _extract_artist_tokens(artist):
    parts = re.split(r",|&|\bfeat\.?\b|\bft\.?\b|\bx\b", artist or "", flags=re.IGNORECASE)
    tokens = []
    for p in parts:
        cleaned = _norm_alnum(p)
        if len(cleaned) >= 2 and cleaned not in tokens:
            tokens.append(cleaned)
    full = _norm_alnum(artist)
    if len(full) >= 2 and full not in tokens:
        tokens.append(full)
    return tokens


def _primary_artist_folder(artist):
    first = re.split(r",|\bfeat\.?\b|\bft\.?\b", artist or "", flags=re.IGNORECASE)[0].strip()
    return clean_filename(first or artist or "Unbekannt")


def _target_track_path(artist, title, album):
    art_folder = _primary_artist_folder(artist)
    alb_folder = clean_filename(album) if album and album.lower() != "single" else "Singles"
    fn = f"{clean_track_title(title)}.mp3"
    return os.path.join(MUSIC_DIR, art_folder, alb_folder, fn)


def get_spotify_client():
    if "HIER_DEIN_CLIENT_SECRET" in SPOTIFY_CLIENT_SECRET:
        raise RuntimeError("Bitte SPOTIFY_CLIENT_SECRET in spotify_sync.py eintragen!")
    auth = SpotifyOAuth(
        client_id=SPOTIFY_CLIENT_ID,
        client_secret=SPOTIFY_CLIENT_SECRET,
        redirect_uri=SPOTIFY_REDIRECT_URI,
        scope="user-library-read playlist-read-private playlist-read-collaborative user-read-recently-played",
        cache_path=CACHE_FILE,
        open_browser=True
    )
    return spotipy.Spotify(auth_manager=auth)


def load_previous_catalog():
    if os.path.exists(CATALOG_FILE):
        try:
            with open(CATALOG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"playlists": {}, "tracks": []}


def track_key(artist, title):
    return f"{_norm_alnum(artist)}::{_norm_alnum(clean_track_title(title))}"


def get_playlist_total(pl):
    for key in ("items", "tracks"):
        val = pl.get(key)
        if isinstance(val, dict) and isinstance(val.get("total"), int):
            return val["total"]
    return 0


def extract_track_obj(item):
    if not isinstance(item, dict):
        return None
    for key in ("track", "item"):
        tr = item.get(key)
        if isinstance(tr, dict) and tr.get("name"):
            return tr
    return None


def add_track_entry(track_map, tr, source_label):
    if not tr or not tr.get("name"):
        return
    artists = ", ".join([a["name"] for a in tr.get("artists", []) if a.get("name")]) or "Unbekannt"
    title = tr["name"]
    album = ((tr.get("album") or {}).get("name")) or "Single"
    dur = int((tr.get("duration_ms") or 0) / 1000)
    key = track_key(artists, title)

    if key not in track_map:
        track_map[key] = {
            "id": tr.get("id") or key,
            "artist": artists,
            "title": title,
            "album": album,
            "duration_sec": dur,
            "sources": [source_label],
            "frequency_score": 1
        }
    else:
        if source_label not in track_map[key]["sources"]:
            track_map[key]["sources"].append(source_label)
        track_map[key]["frequency_score"] += 1


def fetch_all_playlist_items(sp, playlist_id):
    items = []
    offset = 0
    while True:
        try:
            page = sp.playlist_items(playlist_id, limit=100, offset=offset)
        except spotipy.exceptions.SpotifyException as e:
            print(f"    [Hinweis] Playlist {playlist_id} nicht lesbar ({e.http_status}) – wird uebersprungen.")
            return None
        except Exception as e:
            print(f"    [Hinweis] Fehler bei Playlist {playlist_id}: {e} – wird uebersprungen.")
            return None
        batch = page.get("items", [])
        items.extend(batch)
        if len(batch) < 100 or not page.get("next"):
            break
        offset += 100
    return items


def collect_spotify_state(sp, prev_catalog, limit_liked=20):
    track_map = {}
    prev_playlists = prev_catalog.get("playlists") or {}
    if isinstance(prev_playlists, list):
        prev_playlists = {p.get("name", f"pl_{i}"): p for i, p in enumerate(prev_playlists) if isinstance(p, dict)}

    for old_tr in prev_catalog.get("tracks", []):
        k = track_key(old_tr.get("artist", ""), old_tr.get("title", ""))
        if k and k not in track_map:
            copied = dict(old_tr)
            copied["sources"] = list(old_tr.get("sources", []))
            copied["frequency_score"] = int(old_tr.get("frequency_score", 1))
            track_map[k] = copied

    if INCLUDE_LIKED:
        saved = sp.current_user_saved_tracks(limit=min(limit_liked, 50))
        for item in saved.get("items", []):
            add_track_entry(track_map, extract_track_obj(item), "Lieblingssongs")

    if INCLUDE_RECENTLY_PLAYED:
        try:
            recent = sp.current_user_recently_played(limit=30)
            for item in recent.get("items", []):
                add_track_entry(track_map, extract_track_obj(item), "Kuerzlich gehoert")
        except Exception:
            pass

    updated_playlists = {}
    if INCLUDE_ALL_LIBRARY_PLAYLISTS:
        offset = 0
        while True:
            pl_page = sp.current_user_playlists(limit=50, offset=offset)
            pl_items = pl_page.get("items", [])
            for pl in pl_items:
                pl_id = pl.get("id")
                pl_name = pl.get("name") or "Playlist"
                snap = pl.get("snapshot_id") or ""
                total = get_playlist_total(pl)
                if not pl_id:
                    continue

                prev_pl = prev_playlists.get(pl_id) or {}
                unchanged = (
                    prev_pl.get("snapshot_id") == snap
                    and snap != ""
                    and (len(prev_pl.get("track_keys", [])) > 0 or prev_pl.get("tracks_total", 0) == 0)
                )

                if unchanged:
                    real_count = len(prev_pl.get("track_keys", [])) or total
                    print(f"  [Playlist unveraendert] {pl_name} ({real_count} Songs)")
                    for k in prev_pl.get("track_keys", []):
                        if k in track_map and f"Playlist: {pl_name}" not in track_map[k]["sources"]:
                            track_map[k]["sources"].append(f"Playlist: {pl_name}")
                    updated_playlists[pl_id] = prev_pl
                else:
                    raw_items = fetch_all_playlist_items(sp, pl_id)
                    if raw_items is None:
                        if pl_id in prev_playlists:
                            updated_playlists[pl_id] = prev_playlists[pl_id]
                        continue
                    keys_in_pl = []
                    for p_item in raw_items:
                        tr = extract_track_obj(p_item)
                        if tr:
                            add_track_entry(track_map, tr, f"Playlist: {pl_name}")
                            art = ", ".join([a["name"] for a in tr.get("artists", []) if a.get("name")]) or "Unbekannt"
                            keys_in_pl.append(track_key(art, tr["name"]))
                    real_count = len(keys_in_pl)
                    print(f"  [Playlist aktualisiere] {pl_name} ({real_count} Songs)")
                    updated_playlists[pl_id] = {
                        "id": pl_id,
                        "name": pl_name,
                        "snapshot_id": snap,
                        "tracks_total": real_count,
                        "track_keys": keys_in_pl
                    }
            if len(pl_items) < 50 or not pl_page.get("next"):
                break
            offset += 50

    tracks_sorted = sorted(
        track_map.values(),
        key=lambda x: x.get("frequency_score", 1),
        reverse=True
    )
    return tracks_sorted, updated_playlists


def save_spotify_catalog(tracks, playlists):
    os.makedirs(MEMORY_DIR, exist_ok=True)
    artists_seen = sorted({
        a.strip()
        for tr in tracks
        for a in (tr.get("artist") or "").split(",")
        if a.strip()
    })
    payload = {
        "artists": artists_seen,
        "playlists": playlists,
        "tracks": tracks
    }
    with open(CATALOG_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def _find_matching_subdirs(parent_dir, tokens):
    matches = []
    if not tokens or not os.path.isdir(parent_dir):
        return matches
    try:
        entries = os.listdir(parent_dir)
    except OSError:
        return matches
    for entry in entries:
        full_path = os.path.join(parent_dir, entry)
        if not os.path.isdir(full_path):
            continue
        folder_norm = _norm_alnum(entry)
        if any(tok in folder_norm for tok in tokens):
            matches.append(full_path)
    return matches


def _has_track_in_tree(root_dir, title_norm, artist_tokens):
    for root, _, files in os.walk(root_dir):
        for fn in files:
            if fn.startswith("__") or not fn.lower().endswith(AUDIO_EXTS):
                continue
            stem_norm = _norm_alnum(os.path.splitext(fn)[0])
            path_norm = _norm_alnum(os.path.join(root, fn))
            if title_norm in stem_norm or title_norm in path_norm:
                if not artist_tokens or any(tok in path_norm for tok in artist_tokens):
                    return True
    return False


def already_in_local_library(artist, title, album=None):
    t_low = _norm_alnum(clean_track_title(title))
    if not t_low or not os.path.exists(MUSIC_DIR):
        return False

    artist_tokens = _extract_artist_tokens(artist)
    album_tokens = _extract_artist_tokens(album) if album else []

    # 1. Interpret in MUSIC_DIR suchen (inkl. Teil-/Kollabo-Treffern)
    artist_dirs = _find_matching_subdirs(MUSIC_DIR, artist_tokens)

    if artist_dirs:
        # 2. Zuerst in passenden Album-Ordnern suchen
        if album_tokens:
            album_dirs = []
            for a_dir in artist_dirs:
                album_dirs.extend(_find_matching_subdirs(a_dir, album_tokens))
            for alb_dir in album_dirs:
                if _has_track_in_tree(alb_dir, t_low, artist_tokens):
                    return True

        # 3. In allen Unterordnern/Dateien des Interpreten suchen
        for a_dir in artist_dirs:
            if _has_track_in_tree(a_dir, t_low, artist_tokens):
                return True

    # 4. Fallback: falls noch unsortiert direkt in MUSIC_DIR liegend
    try:
        for fn in os.listdir(MUSIC_DIR):
            full_fn = os.path.join(MUSIC_DIR, fn)
            if os.path.isfile(full_fn) and not fn.startswith("__") and fn.lower().endswith(AUDIO_EXTS):
                stem_norm = _norm_alnum(os.path.splitext(fn)[0])
                if t_low in stem_norm and (not artist_tokens or any(tok in stem_norm for tok in artist_tokens)):
                    return True
    except OSError:
        pass

    return False


def get_audio_duration_sec(file_path):
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        file_path
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        if res.returncode == 0 and res.stdout.strip():
            return int(round(float(res.stdout.strip())))
    except Exception:
        pass
    return None


def _match_catalog_track(file_path, catalog_tracks):
    stem_norm = _norm_alnum(os.path.splitext(os.path.basename(file_path))[0])
    path_norm = _norm_alnum(file_path)
    best = None
    best_score = 0

    for tr in catalog_tracks:
        t_norm = _norm_alnum(clean_track_title(tr.get("title", "")))
        if not t_norm or len(t_norm) < 2:
            continue
        if t_norm not in stem_norm and t_norm not in path_norm:
            continue

        score = len(t_norm)
        art_tokens = _extract_artist_tokens(tr.get("artist", ""))
        if any(tok in path_norm for tok in art_tokens):
            score += 50
        if score > best_score:
            best_score = score
            best = tr

    return best


def _retag_and_move(src_path, dst_path, artist, title, album):
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    clean_artist = clean_filename(artist)
    clean_title = clean_track_title(title)
    clean_album = clean_filename(album) or "Single"

    tmp_tagged = os.path.join(os.path.dirname(dst_path), f"__audit_{clean_title}.mp3")
    cmd = [
        "ffmpeg", "-y", "-i", src_path,
        "-metadata", f"artist={clean_artist}",
        "-metadata", f"album_artist={clean_artist}",
        "-metadata", f"title={clean_title}",
        "-metadata", f"album={clean_album}",
        "-codec:a", "copy", tmp_tagged
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and os.path.exists(tmp_tagged):
        if os.path.abspath(src_path) != os.path.abspath(tmp_tagged) and os.path.exists(src_path):
            os.remove(src_path)
        if os.path.exists(dst_path) and os.path.abspath(dst_path) != os.path.abspath(tmp_tagged):
            os.remove(dst_path)
        os.replace(tmp_tagged, dst_path)
    else:
        if os.path.exists(tmp_tagged):
            os.remove(tmp_tagged)
        if os.path.abspath(src_path) != os.path.abspath(dst_path):
            if os.path.exists(dst_path):
                os.remove(dst_path)
            os.replace(src_path, dst_path)


def audit_and_repair_library(fix_mismatch_to_quarantine=True):
    catalog = load_previous_catalog()
    tracks = catalog.get("tracks", [])
    if not tracks:
        print("[Audit] Kein spotify_catalog.json mit Tracks gefunden. Erst Spotify-Sync ausfuehren.")
        return

    files_to_check = []
    for root, _, files in os.walk(MUSIC_DIR):
        if os.path.abspath(root).startswith(os.path.abspath(QUARANTINE_DIR)):
            continue
        for fn in files:
            if fn.startswith("__") or not fn.lower().endswith(AUDIO_EXTS):
                continue
            files_to_check.append(os.path.join(root, fn))

    print(f"\n[Bibliotheks-Audit] Pruefe {len(files_to_check)} Dateien gegen Katalog...")
    repaired = 0
    quarantined = 0

    for fpath in files_to_check:
        tr = _match_catalog_track(fpath, tracks)
        if not tr:
            print(f"  [Unbekannt] {fpath}")
            continue

        expected_dur = tr.get("duration_sec") or 0
        actual_dur = get_audio_duration_sec(fpath)

        if expected_dur and actual_dur and abs(actual_dur - expected_dur) > 25:
            print(
                f"  [Laengen-Fehler] {os.path.basename(fpath)} -> passt zu '{tr['artist']} - {tr['title']}', "
                f"aber Dauer ist {actual_dur}s statt {expected_dur}s!"
            )
            if fix_mismatch_to_quarantine:
                os.makedirs(QUARANTINE_DIR, exist_ok=True)
                q_dst = os.path.join(QUARANTINE_DIR, os.path.basename(fpath))
                os.replace(fpath, q_dst)
                quarantined += 1
                print(f"    -> In Quarantaene verschoben: {q_dst}")
            continue

        dst = _target_track_path(tr["artist"], tr["title"], tr.get("album", "Single"))
        if os.path.abspath(fpath) != os.path.abspath(dst):
            _retag_and_move(fpath, dst, tr["artist"], tr["title"], tr.get("album", "Single"))
            repaired += 1
            print(f"  [Korrigiert] {os.path.basename(fpath)} -> {dst}")

    print(f"[Bibliotheks-Audit fertig] {repaired} korrigiert/sortiert, {quarantined} in Quarantaene.")


def is_bad_candidate(title, artist, duration_sec, target_sec):
    t = (title or "").lower()
    a_low = (artist or "").lower()
    for word in BAD_WORDS:
        if word in t and word not in a_low:
            return f"Wort '{word}' im Titel"
    if "remix" in t and "remix" not in a_low:
        return "Remix-Version"
    if target_sec and duration_sec:
        if abs(duration_sec - target_sec) > 25:
            return f"Laenge weicht ab ({duration_sec}s vs. {target_sec}s)"
    return None


def search_candidates(artist, title):
    cmd = [
        "yt-dlp",
        "--dump-json",
        "--no-playlist",
        "--skip-download",
        f"ytsearch5:{artist} - {title}"
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    out = []
    for line in res.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            info = json.loads(line)
            out.append({
                "title": info.get("title", ""),
                "uploader": info.get("uploader", ""),
                "duration": info.get("duration") or 0,
                "url": info.get("webpage_url") or ""
            })
        except Exception:
            pass
    return out


def ai_approve_candidate(artist, title, album, cand):
    prompt = (
        f"Pruefe, ob dieser Treffer exakt die offizielle Studio-/Originalversion des Spotify-Songs ist.\n"
        f"Spotify-Schema: Interpret='{artist}', Titel='{title}', Album='{album}'\n"
        f"Treffer: '{cand['title']}' / Kanal: '{cand['uploader']}' / Dauer: {cand['duration']}s\n"
        f"WICHTIG: Offizielle YouTube '- Topic' Kanaele sind regulare Studio-Uploads und ERLAUBT, wenn Interpret und Titel passen.\n"
        f"Lehne ab: Live, Konzerte, Covers, Remixe (ausser Song ist selbst ein Remix), Slowed/8D, Mixe oder andere Songs.\n"
        f'Antworte NUR mit JSON: {{"approved": true, "reason": "kurzer Grund"}}'
    )
    try:
        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=json.dumps({"model": MODEL, "prompt": prompt, "stream": False, "format": "json"}).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(json.loads(r.read().decode("utf-8"))["response"])
            return bool(data.get("approved")), data.get("reason", "")
    except Exception as e:
        return False, str(e)


def enforce_spotify_schema(mp3_path, artist, title, album):
    final_path = _target_track_path(artist, title, album)
    os.makedirs(os.path.dirname(final_path), exist_ok=True)
    _retag_and_move(mp3_path, final_path, artist, title, album)


def verify_sorted_library_schema(tracks):
    if not os.path.exists(MUSIC_DIR):
        return
    expected_by_title = {
        clean_track_title(tr["title"]).lower(): tr
        for tr in tracks
    }
    for root, _, files in os.walk(MUSIC_DIR):
        if os.path.abspath(root).startswith(os.path.abspath(QUARANTINE_DIR)):
            continue
        for fn in files:
            if fn.startswith("__") or not fn.lower().endswith(".mp3"):
                continue
            stem_low = os.path.splitext(fn)[0].lower()
            if stem_low in expected_by_title:
                tr = expected_by_title[stem_low]
                expected_fn = f"{clean_track_title(tr['title'])}.mp3"
                if fn != expected_fn:
                    src = os.path.join(root, fn)
                    dst = os.path.join(root, expected_fn)
                    if not os.path.exists(dst):
                        os.replace(src, dst)


def run_media_sorter(tracks):
    if os.path.exists(SORTER_SCRIPT):
        print("\n[Auto-Sortierer] Starte media_sorter.py ...")
        subprocess.run([sys.executable, SORTER_SCRIPT], check=False)
        verify_sorted_library_schema(tracks)


def process_track(artist, title, album, duration_sec=None):
    print(f"\n[Spotify-Agent] Pruefe: {artist} - {title} [{album}]")
    for cand in search_candidates(artist, title):
        reason = is_bad_candidate(cand["title"], artist, cand["duration"], duration_sec)
        if reason:
            print(f"  [Verworfen - Filter] {cand['title']} ({reason})")
            continue
        ok, ai_reason = ai_approve_candidate(artist, title, album, cand)
        if not ok:
            print(f"  [Verworfen - KI] {cand['title']} ({ai_reason})")
            continue
        print(f"  [Freigegeben] {cand['title']} ({cand['duration']}s) -> {ai_reason}")
        if DRY_RUN:
            print("  [DRY_RUN] Kein Download im Testmodus.")
            return True

        temp_prefix = os.path.join(MUSIC_DIR, "__dl_temp")
        for ext in (".mp3", ".webm", ".m4a", ".opus"):
            p = temp_prefix + ext
            if os.path.exists(p):
                os.remove(p)

        subprocess.run([
            "yt-dlp", "-x", "--audio-format", "mp3", "--audio-quality", "0",
            "-o", f"{temp_prefix}.%(ext)s",
            cand["url"]
        ], check=False)

        downloaded_mp3 = temp_prefix + ".mp3"
        if os.path.exists(downloaded_mp3):
            enforce_spotify_schema(downloaded_mp3, artist, title, album)
        return True
    print("  [Kein Treffer]")
    return False


def sync_spotify():
    os.makedirs(MUSIC_DIR, exist_ok=True)
    sp = get_spotify_client()
    prev_catalog = load_previous_catalog()
    tracks, playlists = collect_spotify_state(sp, prev_catalog, limit_liked=MAX_TRACKS_PER_RUN)
    save_spotify_catalog(tracks, playlists)
    print(f"[Spotify] {len(tracks)} Songs in {len(playlists)} Playlists/Staenden gesichert.")

    if AUTO_AUDIT_ON_SYNC and not DRY_RUN:
        audit_and_repair_library()

    candidates = tracks[:MAX_TRACKS_PER_RUN]
    missing_tracks = []
    present_count = 0

    print("\n[Bestands-Check] Pruefe lokale Bibliothek (Interpret -> Album -> Song)...")
    for tr in candidates:
        artist = tr["artist"]
        title = tr["title"]
        album = tr.get("album", "Single")

        if already_in_local_library(artist, title, album=album):
            present_count += 1
            print(f"  [Vorhanden] {artist} - {title} [{album}]")
        else:
            missing_tracks.append(tr)
            print(f"  [Fehlt]     {artist} - {title} [{album}]")

    print(f"\n[Bestands-Check fertig] {present_count} vorhanden, {len(missing_tracks)} fehlen.")

    if not missing_tracks:
        print("[Sync] Alle geprueften Songs sind bereits lokal vorhanden. Nichts zu laden.")
        return

    downloaded_any = False
    for tr in missing_tracks:
        ok = process_track(
            tr["artist"],
            tr["title"],
            album=tr.get("album", "Single"),
            duration_sec=tr.get("duration_sec")
        )
        if ok and not DRY_RUN:
            downloaded_any = True

    if not DRY_RUN and downloaded_any:
        run_media_sorter(tracks)


if __name__ == "__main__":
    sync_spotify()