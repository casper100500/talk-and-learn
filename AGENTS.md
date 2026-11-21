# Talk and Learn project instructions

## Product direction

- This is a backend-focused language-learning project. Prioritize Python, Django,
  PostgreSQL, local AI, speech, and observable backend behavior over elaborate UI work.
- The active prototype opens the newest voice-conversation experience directly.
  Registration, login, and deterministic exercises may remain in the codebase for later,
  but they must not block day-to-day voice testing.
- Keep the mobile client thin and compatible with Expo Go until a native dependency
  such as LiveKit requires a custom development build.

## Development workflow

- Use Docker Compose for Python, Node.js, PostgreSQL, Whisper, tests, and builds.
  Do not install project dependencies directly on Windows.
- The Android emulator is optional and should remain closed unless emulator-specific
  verification is requested. Prefer the physical Android phone through Expo Go.
- For phone development, start Metro with `EXPO_PUBLIC_API_URL` pointing to the PC's
  LAN address. Never commit a machine-specific LAN address.
- Preserve secrets in ignored local environment files. Commit only safe development
  defaults and examples.

## Verification and commits

- Validate backend changes with the containerized Django tests.
- Validate mobile changes with TypeScript and Expo Doctor in the `mobile-check` service.
- For voice changes, test the audio upload, Whisper transcript, and Ollama reply when
  practical; distinguish mocked tests from a real end-to-end result.
- After each completed, verified update, commit all related source changes as one new
  Git commit. Do not leave completed work uncommitted.
- Do not commit generated APKs, screenshots, caches, model data, databases,
  `node_modules`, or secrets.
- Do not push or create a remote repository without an explicit repository destination
  and the required authenticated access.
