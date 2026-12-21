# Talk and Learn with Mira

Practise speaking English or French on a voice call with Mira, an AI tutor. She talks
with you like a friend and corrects you during the call. After the call you get a
written review of your mistakes, and those mistakes become your quizzes.

**A year of daily speaking practice costs from nothing to about $2. Apps that offer
AI conversation cost $40 to $165 a year.**

## Why this project exists

Speaking is the hardest part of a language to practise alone. Apps now offer
conversation with an AI, but mostly in paid plans of $80 a year or more.

I wanted to know what such a conversation really costs. So I built one, recorded the
price of every AI request, and measured it: a short call with its review costs about
**a tenth of a cent**.

Talk and Learn does three things, not everything:

1. **A voice call.** You choose the topic and the length. Mira corrects one clear
   mistake per reply and keeps the conversation going.
2. **A review after the call.** Every mistake with the corrected sentence and a short
   rule, grouped by kind, with a score.
3. **Practice from your own mistakes.** They are saved and come back as quizzes.

## Compared with paid apps

| | Talk and Learn | Duolingo Super | Speak Premium | Learna Pro |
| --- | :---: | :---: | :---: | :---: |
| Video call with an AI tutor | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> |
| Free topic and length | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/no.svg" width="16" alt="no"> | ? |
| Quizzes from your mistakes | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | Plus only | ? |
| Ready lessons | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> |
| Pronunciation check | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> |
| No computer needed | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> |
| Open source | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/no.svg" width="16" alt="no"> |
| Your choice of AI model | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/no.svg" width="16" alt="no"> |
| Languages | 2 | 40+ | several | 1 |
| **Price per year** | **Free – $2**\* | **$80 – $120** | **$84 – $165** | **$40 – $50** |

\* Free with a local AI model on your computer. About $1 to $2 with a paid AI model,
for two short calls a day.

So it does not replace a full course. It replaces the most expensive part, the
conversation, for a very small part of the price.

How the numbers were found:

- **Talk and Learn, paid model:** two short calls a day with OpenAI's `gpt-6-luna`, the cheapest
  model that found all mistakes in my tests. The conversation of a real short call cost $0.0008,
  and its review costs about $0.0004: about $1 a year, more with longer calls.
  Speech recognition, Mira's voice and the grammar checker run on your computer and cost
  nothing. The computer and its electricity are not counted.
- **Talk and Learn, local model:** with [Ollama](docs/local-models.md) the AI model also
  runs on your computer, so nothing is paid. It needs a strong computer and answers
  more slowly.
- **Other apps:** yearly prices on the US App Store on 21 December 2026; an app can show
  several prices. Learna shows yearly prices only in other countries' stores. Similar
  apps: ELSA Speak $75 – $142, Praktika $60 – $140, Talkpal $120.
  Features are from public descriptions and reviews, and they change; "?" means I
  could not find out.

## Demo

A one-minute call with Mira: the greeting, one sentence with mistakes, her correction,
and the review at the end.

https://github.com/user-attachments/assets/c9340ba4-7950-4999-b3f0-6c3094d315ef

## How it works

![How a call works: Mira greets the learner, they talk, then the review is written](docs/images/call-flow.svg)

The phone records your answer, a local Whisper model turns it into text, an AI model
writes Mira's reply, and a local voice (Piper) speaks it. The phone talks only to the
backend: a Django REST API with PostgreSQL.

What the backend takes care of:

- **Corrections you can trust.** A model returns all mistakes as JSON, a second request
  double-checks each one, and plain code rules drop "corrections" that rewrite the
  sentence. A failed review is never shown as "no mistakes".
- **First corrections in a second.** LanguageTool, a local grammar checker, shows its
  findings while the AI writes the full review, and gives them to the AI as hints.
- **Cost under control.** Every paid request is saved with its tokens and price. The app
  shows this month's spending and how many practice days are left, and a monthly limit
  stops the requests.
- **One interface for AI providers.** OpenAI, OpenRouter or local models with Ollama;
  one setting switches between them.
- **Memory between calls.** Mira gets short notes about earlier calls and the learner's
  weak points.
- **Standard engineering.** pytest (about 150 tests), mypy, Black, isort, Flake8, Swagger,
  Docker Compose, GitHub Actions.

## Quick start

### Requirements

- Git and Docker Desktop. Nothing else is installed on the computer: Python, Node.js,
  PostgreSQL and the speech models all run in Docker.
- A phone with [Expo Go](https://expo.dev/go), on the same network as the computer.
- A free [OpenRouter](https://openrouter.ai/keys) key to try it. Free models are often
  busy, so for daily practice use a paid OpenAI key: see
  [Configuration](docs/configuration.md).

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

### 4. Optional: an administrator

```sh
docker compose exec backend python manage.py createsuperuser
```

Django Admin at `http://127.0.0.1:8000/admin/` shows calls, turns, model requests,
mistakes and lessons.

## More documentation

- [Configuration: AI providers, models, spending limit](docs/configuration.md)
- [Development: services, API documentation, commands, project layout](docs/development.md)
- [Local models with Ollama](docs/local-models.md)
- [Whisper on an NVIDIA graphics card](docs/whisper-gpu.md)
- [Android APK build, live reload, and the Windows start helper](docs/android-app.md)
- [Adding a language](docs/adding-a-language.md)

## Technology stack

Python 3.13, Django 6, Django REST Framework, PostgreSQL 17, FastAPI, faster-whisper,
Piper, LanguageTool, OpenAI / OpenRouter / Ollama, Expo and React Native (TypeScript),
Docker Compose, uv, pytest, GitHub Actions.

## Possible next steps

- **Run it in the cloud**, so practice does not need your own computer.
- **Streaming audio**, to make the call feel closer to a real conversation.
- **A real sign-in**, so a learner can move to a new phone and keep their calls.
