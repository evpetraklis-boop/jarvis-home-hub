from __future__ import annotations

import json
import sqlite3
import urllib.request
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "jarvis.db"
NOTES_DIR = ROOT_DIR / "data" / "notes"
ALLOWED_READ_FILES = [
    ROOT_DIR / "AGENTS.md",
    ROOT_DIR / "docs" / "ROADMAP.md",
    ROOT_DIR / "docs" / "VIZE_CHEF_SPEC.md",
]
BLOCKED_SEGMENTS = {"vault", ".git", ".env", "voiceprints", "audio_clips"}


def _is_safe_read_path(path: Path) -> bool:
    try:
        resolved = path.resolve()
        resolved.relative_to(ROOT_DIR.resolve())
    except ValueError:
        return False
    parts = {p.lower() for p in resolved.parts}
    return not (parts & BLOCKED_SEGMENTS)


def init_agent_tables(db_path: Path = DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_channel TEXT NOT NULL DEFAULT 'chat',
                target_agent TEXT NOT NULL,
                risk_level TEXT NOT NULL DEFAULT 'yellow',
                status TEXT NOT NULL DEFAULT 'awaiting_approval',
                title TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                dry_run_preview TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS action_audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                actor TEXT NOT NULL,
                action TEXT NOT NULL,
                risk_level TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


def collect_safe_context(max_chars: int = 4000) -> str:
    chunks: list[str] = []
    for p in ALLOWED_READ_FILES:
        if p.exists() and _is_safe_read_path(p):
            chunks.append(f"--- {p.name} ---\n{p.read_text(encoding='utf-8', errors='ignore')[:1200]}")
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    for note in sorted(NOTES_DIR.glob("*.md"))[:5]:
        if _is_safe_read_path(note):
            chunks.append(f"--- note:{note.name} ---\n{note.read_text(encoding='utf-8', errors='ignore')[:600]}")
    joined = "\n\n".join(chunks)
    return joined[:max_chars]


def classify_risk(target_agent: str, action: str) -> str:
    text = f"{target_agent} {action}".lower()
    if any(k in text for k in ("vault", "delete", "remove", "drop", "move", "shell", "system", "overwrite")):
        return "red"
    if action.lower() in ("read", "status", "search", "summarize"):
        return "green"
    return "yellow"


def enqueue_task(
    target_agent: str,
    action: str,
    title: str,
    payload: dict[str, Any],
    source_channel: str = "chat",
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    init_agent_tables(db_path)
    risk = classify_risk(target_agent, action)
    status = "awaiting_approval" if risk == "red" else "pending"
    payload_json = json.dumps(payload, ensure_ascii=False)
    preview = f"[{risk.upper()}] -> {target_agent}: {action} | {title}"

    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO agent_tasks
                (source_channel, target_agent, risk_level, status, title, payload_json, dry_run_preview)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (source_channel, target_agent, risk, status, title, payload_json, preview),
        )
        task_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO action_audit_log (task_id, actor, action, risk_level, detail)
            VALUES (?, 'vize_chef', 'enqueue_task', ?, ?)
            """,
            (task_id, risk, preview),
        )
        conn.commit()

    return {"task_id": task_id, "risk_level": risk, "status": status, "preview": preview}


def ask_ollama(prompt: str, model: str = "llama3.2", timeout_sec: int = 45) -> str:
    context = collect_safe_context()
    system_msg = (
        "Du bist der Vize-Chef von JARVIS. Du planst Aufgaben für Fach-Agenten "
        "(notes_agent, media_agent, voice_agent), berührst niemals Vault/Secrets und "
        "schlägst bei kritischen Aktionen immer eine Freigabe vor.\n\n"
        f"Freigegebener Kontext:\n{context}"
    )
    body = json.dumps(
        {
            "model": model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt},
            ],
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("message", {}).get("content", "")
