# Talk and Learn

Practise speaking a foreign language on a voice call with Mira, an AI tutor. She talks
with you like a friend, corrects you during the call, and after you say goodbye she
gives you a review of your mistakes with a score.

This is a portfolio project with a backend focus: a Django REST API, PostgreSQL, a
speech service, and LLM features behind one provider interface. The phone app is a
thin client.

## What it costs

Apps for speaking practice with an AI cost about $60 to $165 a year. This project does the
same main job, spoken conversation with corrections, and you pay only for the AI model.

| | Price per year |
| --- | --- |
| **Talk and Learn, free models (OpenRouter)** | **$0** |
| **Talk and Learn, paid model (OpenAI)** | **about $1** |
| Duolingo Super | $79.99 – $119.99 |
| Speak Premium | $83.99 |
| Speak Premium Plus | $119.99 – $164.99 |
| ELSA Speak | $74.99 – $141.99 |
| Praktika Premium | $59.99 – $139.99 |
| Talkpal Premium | $119.99 |

How the numbers were found:

- **The other apps:** yearly prices listed on the US App Store on 21 December 2026. One app can
  have several prices, and other countries have their own: Duolingo Super is $39.99 – $79.99
  in Ukraine.
- **OpenAI:** two short calls a day. A short call with its review costs about $0.0012 with
  `gpt-6-luna`, from the token counts of a real call and of test reviews. Longer calls cost
  more: with ten times as much practice it is about $9 a year.
- **OpenRouter:** the free models allow 50 requests a day with a new key, enough for about
  five short calls. They are sometimes busy.
- **Not included:** the computer that runs the project, and its electricity.

The other apps also have things this project does not: ready courses, many more languages,
and no server to run.

## Demo

A one-minute call with Mira: the greeting, one sentence with mistakes, her correction,
and the review at the end.

https://github.com/user-attachments/assets/c9340ba4-7950-4999-b3f0-6c3094d315ef

## What this project demonstrates

- **A complete voice loop.** The phone records your answer, a local Whisper model turns
  it into text, an LLM writes Mira's reply, and a local neural voice (Piper) speaks it.
- **LLM output you can trust.** The end-of-call review asks a model for all mistakes as
  structured JSON, a second request double-checks every correction, and plain code rules
  drop "corrections" that rewrite the sentence. A review that failed is never shown as
  "no mistakes".
- **One interface for model providers.** Free hosted models through OpenRouter (default),
  paid models through OpenAI, or local models through Ollama. One setting switches
  between them.
- **Free models that take care of themselves.** The backend finds a free OpenRouter model
  that answers, moves on at once when one is busy, and keeps a hard time limit on every
  request.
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

![How a call works: Mira greets the learner, they talk, then the review is written](docs/images/call-flow.svg)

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
| `LLM_PROVIDER` | `openrouter` (default, free models), `openai` (paid models) or `ollama` (local models) |
| `OPENROUTER_API_KEY` | Your OpenRouter key |
| `OPENROUTER_MODEL`, `OPENROUTER_REVIEW_MODEL` | `auto` (default), or one model id for the live chat and for the review |
| `OPENROUTER_FALLBACK_MODELS` | Preferred models, tried first and in this order |
| `OPENAI_API_KEY` | Your OpenAI key, only with `LLM_PROVIDER=openai` |
| `OPENAI_MODEL`, `OPENAI_REVIEW_MODEL` | OpenAI models for the live chat and for the review |
| `OPENAI_REASONING_EFFORT` | How long the OpenAI model may think: `low` (fast and cheap), `medium`, `high` or `default` |
| `OPENAI_SPEND_LIMIT_USD` | OpenAI requests stop when this month cost this many US dollars; empty means no limit |
| `OPENAI_ADMIN_KEY` | Optional OpenAI admin key with only "Usage API Scope: Read", to show the spending OpenAI reports |
| `OPENAI_KEY_ID` | Optional tracking ID (`key_…`) of `OPENAI_API_KEY`, to leave out other keys of the account |

Free models are often busy, and sometimes one stops being free. With `auto` the backend
reads the list of free models from OpenRouter, asks the preferred ones first, moves on
at once when a model refuses, and skips that model for five minutes. The end-of-call
review uses only the preferred models. In the app, Settings shows the provider, the
model in use and today's requests, with a button that runs this check on request. The
learner never picks a model; that is a server setting.

The free models have a daily limit of requests (50 with a new OpenRouter key). When that
is not enough, set `LLM_PROVIDER=openai` and `OPENAI_API_KEY`: a short call then costs
well under one cent. Settings then also shows what the requests cost this
month, and `OPENAI_SPEND_LIMIT_USD` stops them at an amount you choose. The app counts its own
requests, from the tokens OpenAI reports and the prices in `backend/config/settings.py`.
With `OPENAI_ADMIN_KEY` it also reads the real amounts from OpenAI, which include use of the
key outside the app.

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
    llm/          one interface, three providers (OpenRouter, OpenAI, Ollama)
    prompts.py    everything the models are told
    services.py   replies, ending a call, the review
    corrections.py  rules that decide which corrections are real
    grammar.py    quick corrections from LanguageTool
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
- OpenRouter, OpenAI or Ollama for the language models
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
