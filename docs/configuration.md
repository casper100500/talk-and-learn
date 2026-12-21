# Configuration

All settings live in `.env`; `.env.example` describes each one.

| Setting | Meaning |
|---|---|
| `EXPO_PUBLIC_API_URL` | Where the phone finds the backend. In development the app uses the address you opened it from, so home Wi-Fi and Tailscale both work |
| `LLM_PROVIDER` | Who writes Mira's answers until the learner chooses: `openrouter` (default, free models), `openai` (paid models) or `ollama` (local models) |
| `OPENROUTER_API_KEY` | Your OpenRouter key |
| `OPENROUTER_MODEL`, `OPENROUTER_REVIEW_MODEL` | `auto` (default), or one model id for the live chat and for the review |
| `OPENROUTER_FALLBACK_MODELS` | Preferred models, tried first and in this order |
| `OPENAI_API_KEY` | Your OpenAI key |
| `OPENAI_MODEL`, `OPENAI_REVIEW_MODEL` | OpenAI models for the live chat and for the review |
| `OPENAI_REASONING_EFFORT` | How long the OpenAI model may think: `low` (fast and cheap), `medium`, `high` or `default` |
| `OPENAI_SPEND_LIMIT_USD` | OpenAI requests stop when this month cost this many US dollars; empty means no limit |
| `OPENAI_ADMIN_KEY` | Optional OpenAI admin key with only "Usage API Scope: Read", to show the spending OpenAI reports |
| `OPENAI_KEY_ID` | Optional tracking ID (`key_…`) of `OPENAI_API_KEY`, to leave out other keys of the account |

Each learner chooses the AI in the app, under **Settings → Mira's AI**. The owner decides in
Django Admin (**Users**) which ones a learner sees there, with one tick each for OpenRouter,
OpenAI and Ollama. A new learner gets the two free ones; OpenAI costs the owner money, so it
must be ticked.

Free models are often busy, and sometimes one stops being free. With `auto` the backend
reads the list of free models from OpenRouter, asks the preferred ones first, moves on
at once when a model refuses, and skips that model for five minutes. The end-of-call
review uses only the preferred models. In the app, Settings shows the provider, the
model in use and today's requests, with a button that runs this check on request. The
learner never picks a model; that is a server setting.

The free models have a daily limit of requests (50 with a new OpenRouter key). When that
is not enough, set `OPENAI_API_KEY` and choose OpenAI in the app: a short call then costs
well under one cent. Settings then also shows what the requests cost this
month, and `OPENAI_SPEND_LIMIT_USD` stops them at an amount you choose. The app counts its own
requests, from the tokens OpenAI reports and the prices in `backend/config/settings.py`.
With `OPENAI_ADMIN_KEY` it also reads the real amounts from OpenAI, which include use of the
key outside the app.

Models ending in `:free` cost nothing but have a daily request limit, and their
providers may log prompts. Allow free endpoints in OpenRouter's privacy settings,
otherwise requests fail with "No endpoints found".
