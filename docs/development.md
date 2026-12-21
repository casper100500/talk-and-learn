# Development

## Services

| Service | Address | What it does |
|---|---|---|
| `backend` | `http://127.0.0.1:8000` | Django REST API, Django Admin, Swagger |
| `speech` | internal, port 9000 | FastAPI service: Whisper (speech to text) and Piper (voice) |
| `postgres` | internal | PostgreSQL 17 |
| `languagetool` | internal, port 8010 | LanguageTool: quick grammar corrections (optional) |
| `mobile` | port 8081 | Expo development server for the phone |
| `backend-test`, `mobile-check`, `android-build` | on request | Tests, checks and the APK build |

PostgreSQL keeps its data in `data/postgres/` inside the project folder (git-ignored),
so removing the containers does not delete your calls. Stop the stack before you copy
or back up that folder.

## Sign-in

There is no registration on purpose, so a demo starts in seconds. The app asks only for
a name. The backend then creates an account for this phone and gives it a random key,
which the phone keeps in its secure storage and sends with every request.

## API documentation

With the stack running, open Swagger UI at `http://127.0.0.1:8000/swagger/`. Every
endpoint has a short description and shows its request and response bodies. The OpenAPI
schema is at `http://127.0.0.1:8000/api/schema/`.

To try an endpoint, first call `POST /api/auth/device/` with a name. Press **Authorize**
and enter `Token <the token from the answer>`.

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
