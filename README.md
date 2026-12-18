# Talk and Learn

A backend-focused language-learning project with a Django REST API, PostgreSQL,
a local Ollama tutor, and a thin Expo/React Native Android client.

## Current MVP

- Email registration, login, and token authentication
- A seeded English lesson with deterministic answer checking
- Progress attempts stored in the database
- Persistent tutor conversations
- Microphone recording in Expo Go with local Whisper transcription
- Ten-turn spoken practice with audible replies, progress, transcript, and corrections
- Ollama-backed replies with a safe fallback when Ollama is offline
- Django Admin for managing lessons, exercises, attempts, and conversations
- Expo Android client with authentication, lesson, and tutor screens

## Project layout

```text
backend/   Django, REST API, database models, and Ollama integration
mobile/    Expo React Native Android/iOS client
compose.yaml
```

## Set up a new machine

Only three things are installed on the computer itself: Git, Docker Desktop, and
Ollama. Everything else (Python, Node.js, PostgreSQL, Whisper, Piper, Android build
tools) runs in Docker.

### macOS (Apple Silicon)

```sh
# 1. Tools (Homebrew from https://brew.sh first)
brew install git
brew install --cask docker   # then open Docker Desktop once and let it finish starting
brew install ollama
brew services start ollama   # Ollama runs natively so it can use the Apple GPU (Metal)

# 2. Models for the tutor
ollama pull qwen3-vl:4b-instruct-q4_K_M
ollama pull qwen2.5:7b

# 3. Project
git clone https://github.com/casper100500/talk-and-learn.git
cd talk-and-learn
docker compose up --build
```

The first start downloads Docker images and the Whisper models, which takes a while.
Check `http://127.0.0.1:8000/api/health/` once it is up.

For the physical phone in Expo Go, start Metro with the Mac's LAN address:

```sh
EXPO_PUBLIC_API_URL="http://$(ipconfig getifaddr en0):8000/api" docker compose up
```

Notes for the Mac:

- Docker on macOS cannot use the GPU, so Whisper runs on the CPU inside Docker
  (`WHISPER_DEVICE: cpu`). The M1 Pro CPU is still much faster than the old PC.
- `android-build` is written for x86_64 Linux (Android SDK, `java-17-openjdk-amd64`).
  On Apple Silicon run it under emulation:
  `DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose --profile tools run --rm --build android-build`.
  Not yet verified on a Mac.
- Conversations live in `data/postgres/`, which is not in Git. To keep them, export
  on the old machine with
  `docker compose exec postgres pg_dump -U talk_and_learn talk_and_learn > backup.sql`
  and load on the new one with
  `docker compose exec -T postgres psql -U talk_and_learn talk_and_learn < backup.sql`
  (before using the app there).
- `.env` files are ignored by Git. Copy any local overrides by hand.

### Windows

Install Git, Docker Desktop (WSL 2 backend) and Ollama for Windows, pull the same two
models, clone the repository, and run `docker compose up --build`.

## Run the complete development stack

On Windows, double-click `start.bat`: it starts Docker Desktop and all the containers, then
shows the address to open in Expo Go. Use the command below after changing dependencies.

The normal workflow only requires Docker Desktop and Ollama on the host. Python,
Node.js, PostgreSQL, and Android build dependencies run in containers.

```powershell
docker compose up --build
```

This starts PostgreSQL, local Whisper speech recognition, the Django API at `http://127.0.0.1:8000/api/`, Django
Admin at `http://127.0.0.1:8000/admin/`, and the Expo development server on port
`8081`. The backend connects to Ollama on the host computer through
`host.docker.internal`.

PostgreSQL stores its data in `data/postgres/` inside the project folder (git-ignored),
so Docker cleanup such as `docker system prune --volumes` does not delete conversations.
Stop the stack before copying or backing up that folder.

The app practises English and French. Speech recognition uses Whisper `base` for
English and the larger, much more accurate `medium` model for French (about 8 seconds
per answer on a 4-core CPU). The models download once into the persistent
`whisper_models` Docker volume and load in the background when the speech service
starts. Change `WHISPER_MODEL_FR` in `compose.yaml` to `small` for faster but less
accurate results.

Mira speaks English with the phone's own voice. For French the app plays a native
neural voice (Piper `fr_FR-siwis-medium`) from the speech service through
`GET /api/tutor/speech/`; it downloads once into the same `whisper_models` volume on
first use.

### Adding a language

A language is configuration, not new code. Add one entry in each place:

1. `backend/tutor/languages.py`: code, name, Mira's opening and farewell lines, and
   unambiguous goodbye phrases (the offline fallback for ending a call).
2. `mobile/src/languages.ts`: the same code and opening, the native name, the speech
   locale, and `voice: 'server'` unless the phone's own voice sounds native.
3. `mobile/src/Flag.tsx`: the flag drawing.
4. `speech/app.py`: a Whisper model in `WHISPER_MODELS` and a Piper voice in
   `PIPER_VOICES`.
5. `backend/learning/management/commands/seed_demo.py`: a "fix the sentence" lesson.
6. Optional: `backend/practice/exercises.py` `CONFUSABLE` word groups, which give gap
   exercises a third, look-alike option.

Then run `makemigrations` (the language choices change) and test with real calls:
the local models differ a lot from one language to another.

Removing a language works the same way in reverse. Its calls, mistakes and lessons stay
in the database but are hidden from the app and the progress dashboard.

Create an administrator inside the backend container when needed:

```powershell
docker compose exec backend python manage.py createsuperuser
```

## Local Ollama tutor

Install Ollama, then download the configured model:

```powershell
ollama pull qwen3-vl:4b-instruct-q4_K_M
```

Set `OLLAMA_MODEL` to use another installed model. If Ollama is unavailable,
the tutor endpoint returns a clearly marked fallback reply so the rest of the
application remains testable.

## Whisper on an NVIDIA GPU (optional)

On the CPU, French transcription (Whisper `medium`) takes about 10 s per answer. With an
NVIDIA card and Docker GPU support, add this line to `.env` (`:` instead of `;` on Linux):

```dotenv
COMPOSE_FILE=compose.yaml;compose.gpu.yaml
```

and rebuild with `docker compose up -d --build speech`. On a GTX 1060 a French answer then
takes about 1.3 s. A Mac keeps the CPU setup.

## Choosing OpenRouter (default) or Ollama

`LLM_PROVIDER` picks where Mira's text comes from: `openrouter` (default) or `ollama`.
With OpenRouter, Mira uses a hosted model through [OpenRouter](https://openrouter.ai).
The key alone does not choose a model: OpenRouter routes to whichever model id you send.
Create a git-ignored `.env` in the project root (next to `compose.yaml`):

```dotenv
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-...
OPENROUTER_MODEL=z-ai/glm-5.3:free                 # live chat (free)
OPENROUTER_REVIEW_MODEL=z-ai/glm-5.3:free         # end-of-call corrections (free)
```

Then `docker compose up -d backend` again. Set `LLM_PROVIDER=ollama` to use the
local models instead.

Models ending in `:free` cost nothing but have a daily request limit, and their
providers may log prompts: allow free endpoints in OpenRouter's privacy settings,
otherwise requests fail with "No endpoints found". When a model is rate-limited,
`OPENROUTER_FALLBACK_MODELS` are tried; if all fail, Mira's offline reply appears.

## Build and install the Android app

```powershell
docker compose --profile tools run --rm --build android-build
adb install -r artifacts\android\talk-and-learn-release.apk
```

The APK is created entirely in Docker at
`artifacts/android/talk-and-learn-release.apk`. The configured Android emulator
is `TalkAndLearn_API_36`; it reaches the host backend at
`http://10.0.2.2:8000/api`.

For a physical phone, build with the computer's LAN address:

```powershell
$env:EXPO_PUBLIC_API_URL = "http://192.168.1.100:8000/api"
docker compose --profile tools run --rm --build android-build
```

Live reload: Docker Desktop on Windows sends no file-change events through the
`./mobile` bind mount, so the `mobile` service runs Metro from a container-local
mirror that `mobile/scripts/metro-sync.js` updates every second. Edits on Windows
reach the phone within a few seconds without restarting Metro or clearing caches.

The phone and computer must be on the same network. This MVP records one phrase
at a time in Expo Go. A later LiveKit development build can replace it with
lower-latency streaming audio and an animated avatar.

The current APK is suitable for local testing. A Play Store release will need a
private release signing key and an Android App Bundle (`.aab`).

## API documentation

With the stack running, open Swagger UI at `http://127.0.0.1:8000/swagger/`. It lists
every endpoint. The OpenAPI schema itself is at `http://127.0.0.1:8000/api/schema/`.

## Development commands

The backend uses `uv`, with dependencies locked in `backend/uv.lock`. The Docker image
contains the development tools, so nothing is installed on the computer itself.

| Task | With `make` | Without `make` |
|---|---|---|
| Backend tests (pytest) | `make test` | `docker compose --profile tools run --rm backend-test` |
| Black, isort, Flake8, mypy | `make lint` | see the `lint` target in the `Makefile` |
| Format the code | `make format` | `docker compose run --rm --no-deps backend black .` |
| Mobile type check and Expo Doctor | `make mobile-check` | `docker compose --profile tools run --rm mobile-check` |

After changing dependencies in `backend/pyproject.toml`, update the lock file and
rebuild:

```powershell
docker run --rm -v "${PWD}/backend:/app" -w /app ghcr.io/astral-sh/uv:python3.13-bookworm-slim uv lock
docker compose build backend
```

GitHub Actions runs the tests and the code checks on every push to `main` and on every
pull request.

