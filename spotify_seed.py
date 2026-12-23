import os
import re
import sys
import html
import urllib.parse
import urllib.request

BASE_DIR = r"C:\Jarvis_System"
CORE_DIR = os.path.join(BASE_DIR, "core")
if CORE_DIR not in sys.path:
    sys.path.insert(0, CORE_DIR)

import memory_engine as mem_eng

SEARCH_QUERIES = [
    "AnnenMayKantereit",
    "Snow Patrol",
    "Aurora",
    "Rock Classics",
    "Chill Hits"
]

TARGET_COUNT = 20


def fetch_spotify_tracks(query, limit_per_query=8):
    encoded = urllib.parse.quote(query)
    url = f"https://open.spotify.com/search/{encoded}/tracks"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "de-DE,de;q=0.9,en;q=0.8"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            page = resp.read().decode("utf-8", errors="ignore")
    except Exception as err:
        print(f"  [Fehler bei '{query}']: {err}")
        return []

    results = []
    seen = set()

    # Spotify liefert Track-Links + aria-label oder Titel im HTML
    pattern = re.compile(
        r'href="/track/([A-Za-z0-9]{22})"[^>]*?(?:aria-label="([^"]+)"|>([^<]+)<)',
        re.IGNORECASE
    )

    for track_id, aria_label, inner_text in pattern.findall(page):
        raw_title = html.unescape((aria_label or inner_text or "").strip())
        if not raw_title or len(raw_title) < 2:
            continue
        if track_id in seen:
            continue
        seen.add(track_id)

        results.append({
            "title": raw_title,
            "spotify_id": track_id,
            "url": f"https://open.spotify.com/track/{track_id}",
            "query_tag": query
        })
        if len(results) >= limit_per_query:
            break

    return results


def run_seed():
    mem = mem_eng.load_memory()
    existing_titles = {
        item.get("title", "").strip().lower()
        for item in mem.get("media_library", {}).get("music", [])
    }

    added = 0
    print(f"Suche nach bis zu {TARGET_COUNT} Songs auf Spotify...\n")

    for q in SEARCH_QUERIES:
        if added >= TARGET_COUNT:
            break
        print(f"-> Durchsuche Spotify nach: {q}")
        tracks = fetch_spotify_tracks(q, limit_per_query=8)
        for tr in tracks:
            if added >= TARGET_COUNT:
                break
            key = tr["title"].strip().lower()
            if key in existing_titles:
                continue

            mem_eng.add_media_entry(
                mem,
                category="music",
                title=tr["title"],
                meta={
                    "platform": "spotify",
                    "spotify_id": tr["spotify_id"],
                    "url": tr["url"],
                    "search_query": tr["query_tag"]
                },
                source_agent="spotify_seed_agent"
            )
            existing_titles.add(key)
            added += 1
            print(f"  [{added:02d}/{TARGET_COUNT}] {tr['title']} ({tr['url']})")

    print(f"\nFertig! {added} neue Songs wurden in media_library['music'] gespeichert.")
    print(f"Gesamtstand Musik in der Bibliothek: {len(mem['media_library']['music'])} Einträge.")


if __name__ == "__main__":
    run_seed()