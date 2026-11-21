import io
import logging
import os
import tempfile
import threading
import wave
import time
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from faster_whisper import WhisperModel
from piper import PiperVoice, SynthesisConfig
from piper.download_voices import download_voice
from pydantic import BaseModel, Field


app = FastAPI(title="Talk and Learn Speech Service")
logger = logging.getLogger("uvicorn.error")

# Whisper model per language. Measured on a 4-core CPU with learner-style sentences:
#   base   - French 8% / German 31% word errors, ~1.6 s per answer
#   small  - French 6% / German 12%,              ~3.2 s
#   medium - French 3% / German 0%,               ~8.0 s
# English recognition was already good with base, so it stays fast.
DEFAULT_MODEL = os.getenv("WHISPER_MODEL", "base")
WHISPER_MODELS = {
    "en": os.getenv("WHISPER_MODEL_EN", DEFAULT_MODEL),
    "fr": os.getenv("WHISPER_MODEL_FR", "medium"),
    "de": os.getenv("WHISPER_MODEL_DE", "medium"),
}
WHISPER_BEAM_SIZE = int(os.getenv("WHISPER_BEAM_SIZE", "3"))
SUPPORTED_LANGUAGES = set(WHISPER_MODELS)


@lru_cache(maxsize=len(set(WHISPER_MODELS.values())))
def get_model(name: str) -> WhisperModel:
    return WhisperModel(
        name,
        device=os.getenv("WHISPER_DEVICE", "cpu"),
        compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"),
        cpu_threads=os.cpu_count() or 4,
    )


@app.on_event("startup")
def warm_up_models():
    # Load (and on the very first run, download) every model in the background so the
    # first learner turn in each language does not wait for it.
    def load_all():
        for name in dict.fromkeys(WHISPER_MODELS.values()):
            started = time.perf_counter()
            get_model(name)
            logger.info("Whisper model %s ready in %.1fs", name, time.perf_counter() - started)

    threading.Thread(target=load_all, daemon=True).start()


@app.get("/health")
def health():
    return {"status": "ok", "models": WHISPER_MODELS}


@app.post("/transcribe")
async def transcribe(audio: UploadFile = File(...), language: str = Form("en")):
    if language not in SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=400, detail=f"Unsupported language: {language}")
    suffix = Path(audio.filename or "recording.m4a").suffix or ".m4a"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temporary:
        temporary.write(await audio.read())
        temporary_path = temporary.name

    def run_whisper():
        segments, info = get_model(WHISPER_MODELS[language]).transcribe(
            temporary_path,
            language=language,
            beam_size=WHISPER_BEAM_SIZE,
            vad_filter=True,
            # Each answer is a separate short clip; don't let one bad guess snowball.
            condition_on_previous_text=False,
        )
        # Segments decode lazily, so consume them inside the worker thread too.
        return " ".join(segment.text.strip() for segment in segments).strip(), info

    try:
        # Whisper takes seconds on CPU; keep it off the event loop so speech synthesis
        # and health checks still answer while a learner's turn is being transcribed.
        text, info = await run_in_threadpool(run_whisper)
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

