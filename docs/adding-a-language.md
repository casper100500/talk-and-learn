# Adding a language

A language is configuration, not new code. Add one entry in each place:

1. `backend/tutor/languages.py`: code, name, Mira's opening and farewell lines, and
   clear goodbye phrases (the offline fallback for ending a call).
2. `mobile/src/languages.ts`: the same code and opening, the native name, and the speech
   locale.
3. `mobile/src/Flag.tsx`: the flag drawing.
4. `mobile/src/i18n.ts`: the interface texts in that language.
5. `speech/app.py`: a Whisper model in `WHISPER_MODELS` and a Piper voice in
   `PIPER_VOICES`.
6. `backend/learning/management/commands/seed_demo.py`: a "fix the sentence" lesson.
7. Optional: `CONFUSABLE` word groups in `backend/practice/exercises.py`, which give gap
   exercises a third, look-alike option.
8. Optional: quick corrections work if LanguageTool knows the language; when its code differs
   from the app's, add it to `CHECKER_LANGUAGES` in `backend/tutor/grammar.py`.

Then create the migration (the language choices change) and test with real calls,
because models differ a lot from one language to another:

```sh
docker compose run --rm backend python manage.py makemigrations
```

Removing a language works the same way in reverse. Its calls, mistakes and lessons stay
in the database but are hidden from the app and the progress page.
