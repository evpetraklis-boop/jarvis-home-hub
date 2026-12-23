from pathlib import Path
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from app import memory, transcriber, classifier, voice_id

BASE_DIR = Path(__file__).resolve().parent.parent
AUDIO_DIR = BASE_DIR / "data" / "audio_clips"
WEB_DIR = BASE_DIR / "web"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)
WEB_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Jarvis Home Hub")
memory.init_db()
app.mount("/audio", StaticFiles(directory=str(AUDIO_DIR)), name="audio")

class ReviewPayload(BaseModel):
    clip_id: int
    speaker_name: str
    situation: str
    info_type: str
    weight: str
    statement: str = ""
    note: str = ""
    enroll_voice: bool = True

class PersonPayload(BaseModel):
    name: str

class ClipUpdatePayload(BaseModel):
    title: Optional[str] = None
    tags: Optional[str] = None
    transcript: Optional[str] = None

class EventPayload(BaseModel):
    title: str
    event_date: str
    notes: str = ""

def _run_ai_pipeline(audio_path: Path, transcript: str):
    speaker, score = voice_id.identify_speaker(audio_path)
    feedback = memory.get_recent_feedback(8)
    cls = classifier.classify_transcript(transcript, feedback_examples=feedback)
    if speaker != "Unbekannt":
        memory.add_person(speaker)
    return {
        "speaker": speaker,
        "speaker_score": score,
        "situation": cls.get("situation", "Alltag"),
        "info_type": cls.get("info_type", "Gesprächsthema"),
        "weight": cls.get("weight", "mittel"),
        "title": cls.get("title", ""),
        "tags": cls.get("tags", ""),
        "summary": cls.get("summary", ""),
        "engine": cls.get("engine", ""),
    }

@app.get("/")
def serve_hud():
    return FileResponse(WEB_DIR / "index.html")

@app.get("/manifest.json")
def serve_manifest():
    return FileResponse(WEB_DIR / "manifest.json", media_type="application/manifest+json")

@app.get("/icon.svg")
def serve_icon():
    return FileResponse(WEB_DIR / "icon.svg", media_type="image/svg+xml")

@app.get("/api/state")
def get_state():
    return {
        "people": memory.list_people(),
        "voiceprints": voice_id.list_voiceprints(),
        "open_clips": memory.get_open_clips(),
        "recent_facts": memory.get_recent_facts(),
        "events": memory.get_events(),
    }

@app.post("/api/people")
def add_person(payload: PersonPayload):
    if payload.name.strip():
        memory.add_person(payload.name)
    return {"ok": True, "people": memory.list_people()}

@app.delete("/api/voiceprints/{name}")
def remove_voiceprint(name: str):
    deleted = voice_id.delete_voiceprint(name)
    return {"ok": True, "deleted": deleted, "voiceprints": voice_id.list_voiceprints()}

@app.post("/api/events")
def add_event(payload: EventPayload):
    if payload.title.strip() and payload.event_date.strip():
        memory.add_event(payload.title, payload.event_date, payload.notes)
    return {"ok": True, "events": memory.get_events()}

@app.post("/api/upload-audio")
async def upload_audio(file: UploadFile = File(...), source: str = Form("handy"), transcript: str = Form("")):
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = Path(file.filename or "clip.webm").suffix or ".webm"
    filename = f"{source}_{ts}{ext}"
    target = AUDIO_DIR / filename
    target.write_bytes(await file.read())

    auto_text = transcript.strip()
    cut_filename = filename
    if not auto_text:
        try:
            auto_text, cut_filename = transcriber.transcribe_and_cut(target, language="de")
        except Exception as e:
            auto_text = f"[Transkript-Fehler: {e}]"

    # Leere Passiv-Chunks (nur Stille) direkt verwerfen
    if source == "handy_passiv" and not auto_text.strip():
        try:
            target.unlink(missing_ok=True)
        except Exception:
            pass
        return JSONResponse({"ok": True, "skipped": True, "reason": "Stille"})

    ai_target = AUDIO_DIR / cut_filename if (AUDIO_DIR / cut_filename).exists() else target
    ai_meta = _run_ai_pipeline(ai_target, auto_text)
    fallback_title = Path(file.filename or filename).stem
    clip_id = memory.save_clip(
        source=source,
        file_path=cut_filename,
        transcript=auto_text,
        title=ai_meta.get("title") or fallback_title,
        ai_meta=ai_meta,
    )
    return JSONResponse({"ok": True, "clip_id": clip_id, "file": cut_filename, "transcript": auto_text, "ai": ai_meta})

@app.post("/api/clips/{clip_id}/transcribe")
def retranscribe_clip(clip_id: int):
    clip = memory.get_clip(clip_id)
    if not clip:
        raise HTTPException(status_code=404, detail="Clip nicht gefunden")
    target = AUDIO_DIR / Path(clip["file_path"]).name
    text, cut_filename = transcriber.transcribe_and_cut(target, language="de")
    ai_target = AUDIO_DIR / cut_filename if (AUDIO_DIR / cut_filename).exists() else target
    ai_meta = _run_ai_pipeline(ai_target, text)
    memory.update_clip(clip_id, title=ai_meta.get("title") or clip["title"], tags=ai_meta.get("tags") or clip["tags"], transcript=text, ai_meta=ai_meta)
    return {"ok": True, "transcript": text, "file": cut_filename, "ai": ai_meta}

@app.patch("/api/clips/{clip_id}")
def patch_clip(clip_id: int, payload: ClipUpdatePayload):
    if not memory.update_clip(clip_id, title=payload.title, tags=payload.tags, transcript=payload.transcript):
        raise HTTPException(status_code=404, detail="Clip nicht gefunden")
    return {"ok": True}

@app.delete("/api/clips/{clip_id}")
def delete_clip(clip_id: int):
    if not memory.delete_clip(clip_id):
        raise HTTPException(status_code=404, detail="Clip nicht gefunden")
    return {"ok": True, "deleted_id": clip_id}

@app.post("/api/review")
def submit_review(payload: ReviewPayload):
    clip = memory.get_clip(payload.clip_id)
    voice_learned = False
    if clip and payload.enroll_voice:
        target = AUDIO_DIR / Path(clip["file_path"]).name
        voice_learned = voice_id.save_or_update_voiceprint(payload.speaker_name, target)
    memory.submit_hud_review(
        payload.clip_id,
        payload.speaker_name,
        payload.situation,
        payload.info_type,
        payload.weight,
        payload.statement,
        payload.note,
    )
    return {"ok": True, "voice_learned": voice_learned}
