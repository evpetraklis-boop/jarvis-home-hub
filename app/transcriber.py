from pathlib import Path
from typing import Tuple
import numpy as np
import av
import wave

_model = None

def get_model(model_size: str = "small"):
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(model_size, device="cpu", compute_type="int8")
    return _model

def _extract_relevant_wav(src_path: Path, start_s: float, end_s: float, out_path: Path) -> bool:
    try:
        samples = []
        sr = 16000
        with av.open(str(src_path)) as container:
            resampler = av.AudioResampler(format="s16", layout="mono", rate=sr)
            for frame in container.decode(audio=0):
                for rframe in resampler.resample(frame):
                    samples.append(rframe.to_ndarray().reshape(-1))
        if not samples:
            return False
        audio = np.concatenate(samples)
        i0 = max(0, int((start_s - 0.25) * sr))
        i1 = min(len(audio), int((end_s + 0.35) * sr))
        if i1 - i0 < int(0.4 * sr):
            return False
        cut = audio[i0:i1]
        with wave.open(str(out_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(cut.tobytes())
        return True
    except Exception:
        return False

def transcribe_and_cut(audio_path: Path, language: str = "de") -> Tuple[str, str]:
    """Gibt (transkript, relevant_clip_filename) zurück."""
    if not audio_path.exists():
        return "", ""
    model = get_model("small")
    segments, _ = model.transcribe(
        str(audio_path),
        language=language,
        vad_filter=True,
        beam_size=5,
    )
    seg_list = [s for s in segments if s.text.strip()]
    if not seg_list:
        return "", audio_path.name

    text = " ".join(s.text.strip() for s in seg_list).strip()
    start_s = seg_list[0].start
    end_s = seg_list[-1].end

    cut_name = f"{audio_path.stem}_rel.wav"
    cut_path = audio_path.parent / cut_name
    if _extract_relevant_wav(audio_path, start_s, end_s, cut_path):
        return text, cut_name
    return text, audio_path.name

def transcribe_file(audio_path: Path, language: str = "de") -> str:
    txt, _ = transcribe_and_cut(audio_path, language=language)
    return txt
