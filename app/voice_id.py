from pathlib import Path
from typing import Tuple, Optional, List
import numpy as np
import av

VOICEPRINT_DIR = Path(__file__).resolve().parent.parent / "data" / "voiceprints"
VOICEPRINT_DIR.mkdir(parents=True, exist_ok=True)

def _safe_name(name: str) -> str:
    return "".join(c for c in name.strip().lower() if c.isalnum() or c in ("-", "_")) or "unbekannt"

def _load_mono_16k(audio_path: Path) -> np.ndarray:
    samples = []
    with av.open(str(audio_path)) as container:
        resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
        for frame in container.decode(audio=0):
            for rframe in resampler.resample(frame):
                samples.append(rframe.to_ndarray().reshape(-1))
    if not samples:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(samples).astype(np.float32)

def extract_embedding(audio_path: Path) -> Optional[np.ndarray]:
    if not audio_path.exists():
        return None
    y = _load_mono_16k(audio_path)
    if y.size < 1600:
        return None
    energy = np.abs(y)
    thr = max(0.01, float(np.percentile(energy, 40)))
    voiced = y[energy >= thr]
    if voiced.size < 1600:
        voiced = y

    frame_len, hop = 512, 256
    window = np.hanning(frame_len).astype(np.float32)
    frames = [
        np.log(np.abs(np.fft.rfft(voiced[i:i + frame_len] * window)) + 1e-6)
        for i in range(0, len(voiced) - frame_len, hop)
    ]
    if not frames:
        return None
    mat = np.stack(frames, axis=0)
    bands = np.array_split(mat, 32, axis=1)
    vec = np.concatenate([
        np.array([b.mean() for b in bands], dtype=np.float32),
        np.array([b.std() for b in bands], dtype=np.float32),
    ])
    return vec / (np.linalg.norm(vec) + 1e-8)

def save_or_update_voiceprint(speaker_name: str, audio_path: Path) -> bool:
    if not speaker_name or speaker_name.strip().lower() in ("unbekannt", ""):
        return False
    emb = extract_embedding(audio_path)
    if emb is None:
        return False
    out = VOICEPRINT_DIR / f"{_safe_name(speaker_name)}.npy"
    if out.exists():
        old = np.load(out)
        if old.shape == emb.shape:
            emb = old * 0.7 + emb * 0.3
            emb = emb / (np.linalg.norm(emb) + 1e-8)
    np.save(out, emb)
    return True

def delete_voiceprint(speaker_name: str) -> bool:
    out = VOICEPRINT_DIR / f"{_safe_name(speaker_name)}.npy"
    if out.exists():
        out.unlink()
        return True
    return False

def list_voiceprints() -> List[str]:
    return sorted(p.stem.capitalize() for p in VOICEPRINT_DIR.glob("*.npy"))

def identify_speaker(audio_path: Path, threshold: float = 0.86) -> Tuple[str, float]:
    emb = extract_embedding(audio_path)
    if emb is None:
        return "Unbekannt", 0.0
    best_name, best_score = "Unbekannt", 0.0
    for f in VOICEPRINT_DIR.glob("*.npy"):
        ref = np.load(f)
        if ref.shape != emb.shape:
            continue
        score = float(np.dot(emb, ref) / ((np.linalg.norm(emb) * np.linalg.norm(ref)) + 1e-8))
        if score > best_score:
            best_score = score
            best_name = f.stem.capitalize()
    if best_score < threshold:
        return "Unbekannt", round(best_score, 3)
    return best_name, round(best_score, 3)
