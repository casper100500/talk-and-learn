# Local models with Ollama (optional)

By default Mira uses hosted models through OpenRouter. The same app also works with
models that run on your own computer through [Ollama](https://ollama.com). Nothing
leaves the machine then, but replies are slower and need a good graphics card or an
Apple Silicon Mac.

## Set up

1. Install Ollama on the computer itself (not in Docker, so it can use the graphics
   card) and download the two models:

   ```sh
   ollama pull qwen3-vl:4b-instruct-q4_K_M   # live chat
   ollama pull qwen2.5:7b                    # end-of-call review
   ```

2. In the app, open **Settings → Mira's AI** and choose **Free, on this PC**. To make it the
   default for everyone, set `LLM_PROVIDER=ollama` in `.env` and run
   `docker compose up -d backend`.

The backend reaches Ollama on the host through `host.docker.internal:11434`. Set
`OLLAMA_MODEL` or `OLLAMA_REVIEW_MODEL` in `.env` to use other installed models.

## What is different from OpenRouter

- **Review:** a small local model reviews each learner line separately, then a second
  request double-checks every correction. Hosted models review the whole call in one
  request.
- **Model choice in a call:** the app offers the installed models that fit on the
  graphics card (`CHAT_MODEL_MAX_GB`, 5.5 by default) and do not "think" before
  answering.
- **Offline:** if Ollama does not answer, Mira gives a clearly marked fallback reply and
  the call is still saved.

Both providers sit behind one interface in `backend/tutor/llm/`.
