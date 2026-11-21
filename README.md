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

## Run the complete development stack

The normal workflow only requires Docker Desktop and Ollama on the host. Python,
Node.js, PostgreSQL, and Android build dependencies run in containers.

```powershell
docker compose up --build
```

This starts PostgreSQL, local Whisper speech recognition, the Django API at `http://127.0.0.1:8000/api/`, Django
Admin at `http://127.0.0.1:8000/admin/`, and the Expo development server on port
`8081`. The backend connects to Ollama on Windows through
`host.docker.internal`.

PostgreSQL stores its data in `data/postgres/` inside the project folder (git-ignored),
so Docker cleanup such as `docker system prune --volumes` does not delete conversations.
Stop the stack before copying or backing up that folder.

Speech recognition uses Whisper `base` for English and the larger, much more accurate
`medium` model for French and German (about 8 seconds per answer on a 4-core CPU).
The models download once into the persistent `whisper_models` Docker volume and load
in the background when the speech service starts. Change `WHISPER_MODEL_FR` /
`WHISPER_MODEL_DE` in `compose.yaml` to `small` for faster but less accurate results.

Mira speaks English with the phone's own voice. For French and German the app plays
native neural voices (Piper `fr_FR-siwis-medium` and `de_DE-kerstin-medium`) from the
speech service through `GET /api/tutor/speech/`; each voice downloads once into the same
`whisper_models` volume on first use.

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

## API endpoints

```text
GET  /api/health/
POST /api/auth/register/
POST /api/auth/login/
POST /api/auth/logout/
GET  /api/auth/me/
GET  /api/lessons/
GET  /api/lessons/{id}/
POST /api/lessons/{id}/answer/
POST /api/tutor/messages/
```

## Tests

```powershell
docker compose --profile tools run --rm backend-test
docker compose --profile tools run --rm mobile-check
```

