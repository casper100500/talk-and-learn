# Talk and Learn

Practise speaking a foreign language on a voice call with Mira, an AI tutor. She talks
with you like a friend, corrects you during the call, and after you say goodbye she
gives you a review of your mistakes with a score.

This is a portfolio project with a backend focus: a Django REST API, PostgreSQL, a
speech service, and LLM features behind one provider interface. The phone app is a
thin client.

## What this project demonstrates

- **A complete voice loop.** The phone records your answer, a local Whisper model turns
  it into text, an LLM writes Mira's reply, and a local neural voice (Piper) speaks it.
- **LLM output you can trust.** The end-of-call review asks a model for all mistakes as
  structured JSON, a second request double-checks every correction, and plain code rules
  drop "corrections" that rewrite the sentence. A review that failed is never shown as
  "no mistakes".
- **One interface for model providers.** Hosted models through OpenRouter (default, with
  fallback models when one is busy) or local models through Ollama. One setting switches
  between them.
- **Memory between calls.** Mira gets short notes about earlier calls and the learner's
  weak points before each reply.
- **Practice from your own mistakes.** Saved mistakes become quizzes written for the
  learner's level.
- **Observable AI usage.** The model requests of a call are recorded with their
  provider, model, response time and result, and a daily counter tracks the free
  request limit.
- **Standard backend engineering.** uv with a lock file, Black, isort, Flake8, mypy,
  pytest, Swagger, Docker Compose, and GitHub Actions.

## How a call works

A call has three parts: Mira greets the learner, they talk until the learner says
goodbye, and then the review is written.

```mermaid
sequenceDiagram
    actor Phone as Learner<br/>(phone app)
    participant API as Backend<br/>(Django REST)
    participant LLM as LLM<br/>(OpenRouter or Ollama)
    participant Speech as Speech service<br/>(Whisper + Piper)
    participant DB as PostgreSQL

    Note over Phone,DB: 1. Mira greets the learner
    Phone->>API: start a call
    API->>LLM: write a greeting with topic ideas
    LLM-->>API: greeting
    API->>Speech: text to voice
    API-->>Phone: Mira's greeting

    Note over Phone,DB: 2. They talk
    loop until the learner says goodbye
        Phone->>API: recorded answer
        API->>Speech: voice to text
        Speech-->>API: the learner's words
        API->>LLM: write Mira's reply
        LLM-->>API: reply
        API->>DB: save both turns
        API->>Speech: text to voice
        API-->>Phone: Mira's reply
    end

    Note over Phone,DB: 3. The review
    API->>LLM: find the mistakes, then double-check them
    LLM-->>API: corrections
    API->>DB: save review, score and mistakes
    API-->>Phone: review and score
```

The phone talks only to the backend. The backend calls the LLM, the speech service and
the database.

The whole call:

1. The learner picks English or French and calls Mira. She opens with topic ideas.
2. Each answer goes through the steps above. Mira corrects one clear mistake per reply,
   in one short sentence, and keeps the conversation going.
3. Every six answers she offers a short spoken review.
4. The learner ends the call by saying goodbye. A model decides whether a message is a
   goodbye; if no model answers, a short list of goodbye phrases decides.
5. The backend writes the review and the score (accuracy, fluency, vocabulary) and saves
   the mistakes for practice.

## Quick start

### Requirements

- Git and Docker Desktop. Nothing else is installed on the computer: Python, Node.js,
  PostgreSQL and the speech models all run in Docker.
- A phone with [Expo Go](https://expo.dev/go), on the same network as the computer.
- A free [OpenRouter](https://openrouter.ai/keys) key. Without a key the app still
  runs, but Mira only gives a marked fallback reply.

### 1. Clone and configure

```sh
git clone https://github.com/casper100500/talk-and-learn.git
cd talk-and-learn
cp .env.example .env
```

Open `.env` and set two values:

- `OPENROUTER_API_KEY`: your key.
- `EXPO_PUBLIC_API_URL`: `http://<address of this computer>:8000/api`. On a Mac,
  `ipconfig getifaddr en0` prints the address; on Windows, use `ipconfig`.

### 2. Start

```sh
docker compose up --build
```

The first start takes several minutes: it builds the images and downloads the Whisper
models. The stack is ready when `http://127.0.0.1:8000/api/health/` answers.

### 3. Open the app

In Expo Go on the phone, open `exp://<address of this computer>:8081`. Enter a
nickname, pick a language, and call Mira.

There is no registration on purpose, so a demo starts in seconds. The app asks only for
a name. The backend then creates an account for this phone and gives it a random key,
which the phone keeps in its secure storage and sends with every request.

### 4. Optional: an administrator

```sh
docker compose exec backend python manage.py createsuperuser
```

Django Admin at `http://127.0.0.1:8000/admin/` shows calls, turns, model requests,
mistakes and lessons.

## Services

| Service | Address | What it does |
|---|---|---|
| `backend` | `http://127.0.0.1:8000` | Django REST API, Django Admin, Swagger |
| `speech` | internal, port 9000 | FastAPI service: Whisper (speech to text) and Piper (voice) |
| `postgres` | internal | PostgreSQL 17 |
| `mobile` | port 8081 | Expo development server for the phone |
| `backend-test`, `mobile-check`, `android-build` | on request | Tests, checks and the APK build |

PostgreSQL keeps its data in `data/postgres/` inside the project folder (git-ignored),
so removing the containers does not delete your calls. Stop the stack before you copy
or back up that folder.

## API documentation

With the stack running, open Swagger UI at `http://127.0.0.1:8000/swagger/`. Every
endpoint has a short description and shows its request and response bodies. The OpenAPI
schema is at `http://127.0.0.1:8000/api/schema/`.

To try an endpoint, first call `POST /api/auth/device/` with a name. Press **Authorize**
and enter `Token <the token from the answer>`.

## Configuration

All settings live in `.env`; `.env.example` describes each one.

| Setting | Meaning |
|---|---|
| `EXPO_PUBLIC_API_URL` | Where the phone finds the backend |
| `LLM_PROVIDER` | `openrouter` (default) or `ollama` |
| `OPENROUTER_API_KEY` | Your OpenRouter key |
| `OPENROUTER_MODEL`, `OPENROUTER_REVIEW_MODEL` | Models for the live chat and for the review |
| `OPENROUTER_FALLBACK_MODELS` | Tried when a model is busy or rate-limited |

Models ending in `:free` cost nothing but have a daily request limit, and their
providers may log prompts. Allow free endpoints in OpenRouter's privacy settings,
otherwise requests fail with "No endpoints found".

Optional setups have their own pages:

- [Local models with Ollama](docs/local-models.md)
- [Whisper on an NVIDIA graphics card](docs/whisper-gpu.md)
- [Android APK build, live reload, and the Windows start helper](docs/android-app.md)
- [Adding a language](docs/adding-a-language.md)

## Development commands

Both Python services use `uv`, with dependencies locked in `backend/uv.lock` and
`speech/uv.lock`. The backend image contains the development tools.

| Task | With `make` | Without `make` |
|---|---|---|
| Start everything | `make up` | `docker compose up --build` |
| Backend tests (pytest) | `make test` | `docker compose --profile tools run --rm --build backend-test` |
| Black, isort, Flake8, mypy, API schema check | `make lint` | see the `lint` target in the `Makefile` |
| Format the code | `make format` | `docker compose run --rm --no-deps backend black .` |
| Mobile type check and Expo Doctor | `make mobile-check` | `docker compose --profile tools run --rm --build mobile-check` |

After changing dependencies in `backend/pyproject.toml`, update the lock file and
rebuild:

```sh
docker run --rm -v "$PWD/backend:/app" -w /app ghcr.io/astral-sh/uv:python3.13-bookworm-slim uv lock
docker compose build backend
```

For the speech service, do the same with `speech`, `python3.12` and
`docker compose build speech`.

GitHub Actions runs the tests and the code checks on every push to `main` and on every
pull request.

## Project layout

```text
backend/
  accounts/     learners: a phone signs in with a nickname and gets a token
  tutor/        calls with Mira
    llm/          one interface, two providers (OpenRouter, Ollama)
    prompts.py    everything the models are told
    services.py   replies, ending a call, the review
    corrections.py  rules that decide which corrections are real
    memory.py     notes about earlier calls and weak points
    speech.py     clients of the speech service
  practice/     saved mistakes, exercises and quizzes
  learning/     seeded lessons used to fill up practice sessions
  config/       Django settings and URLs
  tests/        pytest tests, one file per feature
speech/         FastAPI service: Whisper and Piper
mobile/         Expo / React Native app (TypeScript)
docs/           optional setups
scripts/        helper scripts
compose.yaml
```

## Technology stack

- Python 3.13, Django 6, Django REST Framework, drf-spectacular
- PostgreSQL 17
- FastAPI, faster-whisper, Piper
- OpenRouter or Ollama for the language models
- Expo, React Native, TypeScript
- Docker Compose, uv, pytest, Black, isort, Flake8, mypy, GitHub Actions

## Possible next steps

- **Streaming audio.** Today each answer is one upload and one reply. Streaming would
  make the call feel closer to a real conversation.
- **A background task queue.** The end-of-call review runs while Mira says goodbye. A
  queue such as Celery would let it run fully outside the request.
- **A real sign-in.** Email with a confirmation message, or Google, so a learner can
  move to a new phone and keep their calls. The email and password endpoints already
  exist in the API; the app does not show them.
- **A production setup.** The project runs in development mode on one computer.
