# Talk and Learn with Mira

Practise speaking English or French on a video call with Mira, your AI tutor.
**Free and open source.**

https://github.com/user-attachments/assets/c9340ba4-7950-4999-b3f0-6c3094d315ef

## How it looks

| Home | Call with Mira | Review | Quiz |
| :---: | :---: | :---: | :---: |
| <img src="docs/images/screens/home.jpg" width="200" alt="Home screen: video call, practice, progress and settings"> | <img src="docs/images/screens/call.jpg" width="200" alt="Video call: Mira corrects a sentence, with the right words in green"> | <img src="docs/images/screens/review.jpg" width="200" alt="Call review: a wrong sentence in red with its correction and a short rule"> | <img src="docs/images/screens/quiz.jpg" width="200" alt="Quiz made from the mistakes of earlier calls"> |

## What makes it different

- **Talk about anything, as long as you want.** No fixed program: you choose the topic,
  and Mira talks with you like a friend.
- **Every mistake explained.** After the call you see the whole conversation, with your
  mistakes in red. Tap one to see the right sentence and a short rule. Mira can also correct
  you during the call, or just talk: you choose.
- **Quizzes from your own mistakes.** Other apps repeat the mistakes of their program.
  Here you practise what you really said wrong.
- **Free.** You do not pay for a subscription.

## Compared with other apps

| | <img src="docs/images/apps/mira.jpg" width="44" alt=""><br>Talk and Learn | <img src="docs/images/apps/duolingo.jpg" width="44" alt=""><br>Duolingo | <img src="docs/images/apps/speak.jpg" width="44" alt=""><br>Speak | <img src="docs/images/apps/learna.jpg" width="44" alt=""><br>Learna AI |
| --- | :---: | :---: | :---: | :---: |
| Video call with an AI tutor | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> |
| Free topic and length | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/no.svg" width="16" alt="no"> | ? |
| Quizzes from your own mistakes | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | ? |
| Ready lessons | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> |
| Pronunciation check | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> |
| No computer needed | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/yes.svg" width="20" alt="yes"> |
| Open source | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/no.svg" width="16" alt="no"> |
| Your choice of AI model | <img src="docs/images/yes.svg" width="20" alt="yes"> | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/no.svg" width="16" alt="no"> | <img src="docs/images/no.svg" width="16" alt="no"> |
| Languages | 2 | 40+ | several | 1 |
| **Price per year, about** | **Free**\* | **$80 – $120** | **$84 – $165** | **$40 – $50** |

\* Free with two of the three AI choices below.

## Choose your AI

Each person chooses in the app who writes Mira's answers. The owner of the computer decides
which choices each person has.

| AI | Price | Good to know |
| --- | --- | --- |
| **OpenRouter** | Free | Nothing to install. About 3 short calls a day; often busy |
| **Ollama** | Free | Runs on your own computer, with no daily limit. Slower and simpler answers |
| **OpenAI** | About $2 a year | The best answers, and fast |

The price is for about four short calls a day: [how it was counted](docs/costs.md).

## How it works

![How a call works: Mira greets the learner, they talk, then the review is written](docs/images/call-flow.svg)

The phone records your answer, a local Whisper model turns it into text, an AI model
writes Mira's reply, and a local voice (Piper) speaks it. The phone talks only to the
backend: a Django REST API with PostgreSQL.

What the backend takes care of:

- **Corrections you can trust.** A model returns all mistakes as JSON, and plain code rules
  drop "corrections" that change nothing or are not possible. For the free models, which
  sometimes invent mistakes, a second request checks each one. A failed review is never shown as "no mistakes".
- **First corrections in a second.** LanguageTool, a local grammar checker, shows its
  findings while the AI writes the full review, and gives them to the AI as hints.
- **Cost under control.** Every paid request is saved with its tokens and price. The app
  shows this month's spending and how many practice days are left, and a monthly limit
  stops the requests.
- **One interface for AI providers.** OpenAI, OpenRouter or local models with Ollama,
  chosen per learner, with permissions in Django Admin.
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
mistakes and lessons. Under **Users** you tick which AI each learner may choose.

## More documentation

- [How the prices were found](docs/costs.md)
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
