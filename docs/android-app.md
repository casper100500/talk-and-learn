# Android app: APK build and live reload (optional)

Day to day, the app runs in Expo Go on a phone and needs no build. This page is for
building an installable APK.

## Build the APK in Docker

```sh
docker compose --profile tools run --rm --build android-build
adb install -r artifacts/android/talk-and-learn-release.apk
```

The APK is built with the address in `EXPO_PUBLIC_API_URL` from `.env`, so the phone can
reach the backend. Without it, the build uses `http://10.0.2.2:8000/api`, which is how
an Android emulator reaches the host computer.

The build image is written for x86_64 Linux. On an Apple Silicon Mac, run it under
emulation (not yet verified):

```sh
DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose --profile tools run --rm --build android-build
```

This APK is for local testing. A Play Store release needs a private signing key and an
Android App Bundle (`.aab`).

## Live reload on Windows

Docker Desktop on Windows sends no file-change events through the `./mobile` folder
mount. The `mobile` service therefore runs Metro from a copy inside the container, which
`mobile/scripts/metro-sync.js` updates every second. Edits reach the phone within a few
seconds.

## One-click start on Windows

`scripts/start-windows.bat` starts Docker Desktop, starts the containers, waits until
they answer, and prints the address to open in Expo Go. It does the same as
`docker compose up -d`.
