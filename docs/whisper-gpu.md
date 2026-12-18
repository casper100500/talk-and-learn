# Whisper on an NVIDIA graphics card (optional)

Speech recognition runs on the CPU by default. English uses the Whisper `base` model,
French the larger and much more accurate `medium` model, which takes about 10 seconds
per answer on a 4-core CPU.

With an NVIDIA card and Docker GPU support (Windows or Linux), add this line to `.env`:

```dotenv
COMPOSE_FILE=compose.yaml;compose.gpu.yaml
```

Use `:` instead of `;` on Linux. Then rebuild the speech service:

```sh
docker compose up -d --build speech
```

On a GTX 1060 a French answer then takes about 1.3 seconds.

Docker on macOS cannot use the graphics card, so a Mac keeps the CPU setup.

To trade accuracy for speed on the CPU, change `WHISPER_MODEL_FR` in `compose.yaml` to
`small`.
