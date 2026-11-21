import os
import tempfile
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from faster_whisper import WhisperModel


app = FastAPI(title="Talk and Learn Speech Service")


@lru_cache(maxsize=1)
def get_model() -> WhisperModel:
    return WhisperModel(
        os.getenv("WHISPER_MODEL", "base"),
        device=os.getenv("WHISPER_DEVICE", "cpu"),
        compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"),
    )


@app.get("/health")
def health():
    return {"status": "ok", "model": os.getenv("WHISPER_MODEL", "base")}


SUPPORTED_LANGUAGES = {"en", "fr", "de"}


@app.post("/transcribe")
async def transcribe(audio: UploadFile = File(...), language: str = Form("en")):
    if language not in SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=400, detail=f"Unsupported language: {language}")
    suffix = Path(audio.filename or "recording.m4a").suffix or ".m4a"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temporary:
        temporary.write(await audio.read())
        temporary_path = temporary.name

    try:
        segments, info = get_model().transcribe(
            temporary_path,
            language=language,
            beam_size=3,
            vad_filter=True,
        )
        text = " ".join(segment.text.strip() for segment in segments).strip()
        if not text:
            raise HTTPException(status_code=422, detail="No speech was detected.")
        return {"text": text, "language": info.language}
    finally:
        Path(temporary_path).unlink(missing_ok=True)

