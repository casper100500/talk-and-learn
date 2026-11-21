import io
import os
import tempfile
import wave
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from faster_whisper import WhisperModel
from piper import PiperVoice, SynthesisConfig
from piper.download_voices import download_voice
from pydantic import BaseModel, Field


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


# ---- Text to speech (Piper neural voices, run locally on the CPU) ----------------------
# Native female voices so Mira sounds French in French and German in German, instead of
# the phone reading foreign text with an English voice.
PIPER_VOICES = {
    "en": os.getenv("PIPER_VOICE_EN", "en_US-amy-medium"),
    "fr": os.getenv("PIPER_VOICE_FR", "fr_FR-siwis-medium"),
    "de": os.getenv("PIPER_VOICE_DE", "de_DE-kerstin-medium"),
}
PIPER_DIR = Path(os.getenv("PIPER_VOICE_DIR", "/models/piper"))
# Slightly slower than normal speech, which is easier for learners to follow.
PIPER_LENGTH_SCALE = float(os.getenv("PIPER_LENGTH_SCALE", "1.1"))


class SynthesisRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language: str = "en"


@lru_cache(maxsize=len(PIPER_VOICES))
def get_voice(name: str) -> PiperVoice:
    model_path = PIPER_DIR / f"{name}.onnx"
    if not model_path.exists():
        PIPER_DIR.mkdir(parents=True, exist_ok=True)
        download_voice(name, PIPER_DIR)
    return PiperVoice.load(model_path)


@app.post("/synthesize")
def synthesize(request: SynthesisRequest):
    if request.language not in PIPER_VOICES:
        raise HTTPException(status_code=400, detail=f"Unsupported language: {request.language}")
    voice = get_voice(PIPER_VOICES[request.language])
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        voice.synthesize_wav(request.text, wav_file, syn_config=SynthesisConfig(length_scale=PIPER_LENGTH_SCALE))
    return Response(content=buffer.getvalue(), media_type="audio/wav")

