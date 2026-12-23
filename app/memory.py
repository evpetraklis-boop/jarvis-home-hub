import sqlite3
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "jarvis.db"
AUDIO_DIR = Path(__file__).resolve().parent.parent / "data" / "audio_clips"

def get_conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS people (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, voiceprint_path TEXT, notes TEXT DEFAULT '')")
    cur.execute("CREATE TABLE IF NOT EXISTS audio_clips (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, source TEXT NOT NULL, file_path TEXT NOT NULL, title TEXT DEFAULT '', tags TEXT DEFAULT '', transcript TEXT DEFAULT '', ai_guess_speaker TEXT DEFAULT 'Unbekannt', ai_speaker_score REAL DEFAULT 0.0, ai_guess_situation TEXT DEFAULT 'Alltag', ai_guess_info_type TEXT DEFAULT 'Gesprächsthema', ai_guess_weight TEXT DEFAULT 'mittel', ai_summary TEXT DEFAULT '', ai_engine TEXT DEFAULT '', status TEXT DEFAULT 'offen')")
    cur.execute("CREATE TABLE IF NOT EXISTS facts (id INTEGER PRIMARY KEY AUTOINCREMENT, clip_id INTEGER, speaker_name TEXT, situation TEXT, info_type TEXT, weight TEXT, relevance_score INTEGER, statement TEXT, created_at TEXT NOT NULL)")
    cur.execute("CREATE TABLE IF NOT EXISTS feedback_rules (id INTEGER PRIMARY KEY AUTOINCREMENT, clip_id INTEGER, speaker_name TEXT, situation TEXT, info_type TEXT, weight TEXT, note TEXT DEFAULT '', created_at TEXT NOT NULL)")
    cur.execute("CREATE TABLE IF NOT EXISTS hub_events (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, event_date TEXT NOT NULL, notes TEXT DEFAULT '', created_at TEXT NOT NULL)")

    cols = {r["name"] for r in cur.execute("PRAGMA table_info(audio_clips)").fetchall()}
    additions = {
        "title": "TEXT DEFAULT ''",
        "tags": "TEXT DEFAULT ''",
        "ai_speaker_score": "REAL DEFAULT 0.0",
        "ai_guess_info_type": "TEXT DEFAULT 'Gesprächsthema'",
        "ai_guess_weight": "TEXT DEFAULT 'mittel'",
        "ai_summary": "TEXT DEFAULT ''",
        "ai_engine": "TEXT DEFAULT ''",
    }
    for col, ddl in additions.items():
        if col not in cols:
            cur.execute(f"ALTER TABLE audio_clips ADD COLUMN {col} {ddl}")

    for name in ["Ich", "Unbekannt"]:
        cur.execute("INSERT OR IGNORE INTO people (name) VALUES (?)", (name,))
    conn.commit()
    conn.close()

def list_people():
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM people ORDER BY name").fetchall()]
    conn.close()
    return rows

def add_person(name: str):
    conn = get_conn()
    conn.execute("INSERT OR IGNORE INTO people (name) VALUES (?)", (name.strip(),))
    conn.commit()
    conn.close()

def save_clip(source: str, file_path: str, transcript: str = "", title: str = "", ai_meta: dict = None):
    m = ai_meta or {}
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO audio_clips
        (created_at, source, file_path, title, tags, transcript, ai_guess_speaker, ai_speaker_score,
         ai_guess_situation, ai_guess_info_type, ai_guess_weight, ai_summary, ai_engine, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'offen')""",
        (
            datetime.now().isoformat(timespec="seconds"),
            source,
            file_path,
            m.get("title") or title,
            m.get("tags") or "",
            transcript,
            m.get("speaker") or "Unbekannt",
            float(m.get("speaker_score") or 0.0),
            m.get("situation") or "Alltag",
            m.get("info_type") or "Gesprächsthema",
            m.get("weight") or "mittel",
            m.get("summary") or "",
            m.get("engine") or "",
        ),
    )
    clip_id = cur.lastrowid
    conn.commit()
    conn.close()
    return clip_id

def update_clip(clip_id: int, title: str = None, tags: str = None, transcript: str = None, ai_meta: dict = None):
    conn = get_conn()
    cur = conn.cursor()
    row = cur.execute("SELECT * FROM audio_clips WHERE id = ?", (clip_id,)).fetchone()
    if not row:
        conn.close()
        return False
    m = ai_meta or {}
    cur.execute(
        """UPDATE audio_clips SET
        title = ?, tags = ?, transcript = ?,
        ai_guess_speaker = COALESCE(?, ai_guess_speaker),
        ai_speaker_score = COALESCE(?, ai_speaker_score),
        ai_guess_situation = COALESCE(?, ai_guess_situation),
        ai_guess_info_type = COALESCE(?, ai_guess_info_type),
        ai_guess_weight = COALESCE(?, ai_guess_weight),
        ai_summary = COALESCE(?, ai_summary),
        ai_engine = COALESCE(?, ai_engine)
        WHERE id = ?""",
        (
            row["title"] if title is None else title,
            row["tags"] if tags is None else tags,
            row["transcript"] if transcript is None else transcript,
            m.get("speaker"),
            m.get("speaker_score"),
            m.get("situation"),
            m.get("info_type"),
            m.get("weight"),
            m.get("summary"),
            m.get("engine"),
            clip_id,
        ),
    )
    conn.commit()
    conn.close()
    return True

def get_clip(clip_id: int):
    conn = get_conn()
    row = conn.execute("SELECT * FROM audio_clips WHERE id = ?", (clip_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def delete_clip(clip_id: int) -> bool:
    conn = get_conn()
    cur = conn.cursor()
    row = cur.execute("SELECT file_path FROM audio_clips WHERE id = ?", (clip_id,)).fetchone()
    if not row:
        conn.close()
        return False
    audio_file = AUDIO_DIR / Path(row["file_path"]).name
    if audio_file.exists() and audio_file.is_file():
        audio_file.unlink()
    cur.execute("DELETE FROM audio_clips WHERE id = ?", (clip_id,))
    conn.commit()
    conn.close()
    return True

def get_open_clips():
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM audio_clips WHERE status = 'offen' ORDER BY id DESC").fetchall()]
    conn.close()
    return rows

def get_recent_feedback(limit: int = 8):
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM feedback_rules ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
    conn.close()
    return rows

def get_recent_facts(limit: int = 30):
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM facts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
    conn.close()
    return rows

def get_events():
    conn = get_conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM hub_events ORDER BY event_date ASC, id DESC").fetchall()]
    conn.close()
    return rows

def add_event(title: str, event_date: str, notes: str = ""):
    conn = get_conn()
    conn.execute(
        "INSERT INTO hub_events (title, event_date, notes, created_at) VALUES (?, ?, ?, ?)",
        (title.strip(), event_date.strip(), notes.strip(), datetime.now().isoformat(timespec="seconds")),
    )
    conn.commit()
    conn.close()

def submit_hud_review(clip_id: int, speaker_name: str, situation: str, info_type: str, weight: str, statement: str, note: str = ""):
    score_map = {"hoch": 90, "mittel": 55, "niedrig": 20}
    score = score_map.get(weight, 50)
    if info_type == "Unwichtig" or situation == "Sarkasmus/Witz":
        score = min(score, 25)
    now = datetime.now().isoformat(timespec="seconds")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO people (name) VALUES (?)", (speaker_name,))
    cur.execute("UPDATE audio_clips SET status = 'bewertet' WHERE id = ?", (clip_id,))
    cur.execute(
        "INSERT INTO facts (clip_id, speaker_name, situation, info_type, weight, relevance_score, statement, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (clip_id, speaker_name, situation, info_type, weight, score, statement, now),
    )
    cur.execute(
        "INSERT INTO feedback_rules (clip_id, speaker_name, situation, info_type, weight, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (clip_id, speaker_name, situation, info_type, weight, note, now),
    )
    conn.commit()
    conn.close()
