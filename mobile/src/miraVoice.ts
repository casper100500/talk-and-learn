import { useAudioPlayer, useAudioPlayerStatus } from 'expo-audio';
import * as Speech from 'expo-speech';
import { useCallback, useEffect, useRef, useState } from 'react';

import { apiUrl } from './api';
import { getVoiceSpeed, VOICE_RATES } from './voiceSpeed';
import { PracticeLanguage } from './languages';

// If the server voice has not started by then, fall back to the phone's voice.
const SERVER_START_TIMEOUT_MS = 12000;
// Poll playback often so Mira's mouth starts with the first sound, not up to half a second later.
const STATUS_INTERVAL_MS = 100;

/**
 * Mira's voice for one call.
 * - 'device' languages use the phone's text-to-speech (good for English).
 * - 'server' languages stream a native neural voice from the backend (French),
 *   because phones without that voice installed read the text with an English accent.
 *
 * `preparing` covers the wait before any sound (server synthesis, download, buffering);
 * `speaking` is true only while audio is actually playing, so the avatar's mouth and the
 * sound-wave cue match what the learner hears.
 */
export function useMiraVoice(language: PracticeLanguage, token: string) {
  const player = useAudioPlayer(null, { updateInterval: STATUS_INTERVAL_MS });
  const status = useAudioPlayerStatus(player);
  const [preparing, setPreparing] = useState(false);
  const [deviceSpeaking, setDeviceSpeaking] = useState(false);
  const [serverSpeaking, setServerSpeaking] = useState(false);
  const waitingForServer = useRef(false);
  // How long the last line took from say() to the first sound, for the call screen's step lights.
  const askedAt = useRef(0);
  const [startDelayMs, setStartDelayMs] = useState<number>();
  const fallbackTimer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const sayOnDevice = useCallback((text: string) => {
    setPreparing(true);
    Speech.speak(text, {
      language: language.speechLocale,
      rate: VOICE_RATES[getVoiceSpeed()],
      onStart: () => {
        setStartDelayMs(Date.now() - askedAt.current);
        setPreparing(false);
        setDeviceSpeaking(true);
      },
      onDone: () => {
        setPreparing(false);
        setDeviceSpeaking(false);
      },
      onStopped: () => {
        setPreparing(false);
        setDeviceSpeaking(false);
      },
      onError: () => {
        setPreparing(false);
        setDeviceSpeaking(false);
      },
    });
  }, [language.speechLocale]);

  // Server clip: speaking starts when playback really moves and ends when it stops.
  useEffect(() => {
    const audible = status.playing && !status.isBuffering && status.currentTime > 0;
    if (waitingForServer.current && audible) {
      waitingForServer.current = false;
      clearTimeout(fallbackTimer.current);
      setStartDelayMs(Date.now() - askedAt.current);
      setPreparing(false);
      setServerSpeaking(true);
      return;
    }
    if (serverSpeaking && (status.didJustFinish || (!status.playing && !status.isBuffering))) {
      setServerSpeaking(false);
    }
  }, [serverSpeaking, status.playing, status.didJustFinish, status.isBuffering, status.currentTime]);

  const say = useCallback((text: string) => {
    askedAt.current = Date.now();
    setStartDelayMs(undefined);
    if (language.voice === 'device') {
      sayOnDevice(text);
      return;
    }
    waitingForServer.current = true;
    setServerSpeaking(false);
    setPreparing(true);
    const query = `language=${language.code}&speed=${getVoiceSpeed()}&text=${encodeURIComponent(text)}`;
    player.replace({ uri: apiUrl(`/tutor/speech/?${query}`), headers: { Authorization: `Token ${token}` } });
    player.play();
    clearTimeout(fallbackTimer.current);
    fallbackTimer.current = setTimeout(() => {
      if (!waitingForServer.current) return;
      waitingForServer.current = false;
      player.pause();
      sayOnDevice(text);
    }, SERVER_START_TIMEOUT_MS);
  }, [language.voice, language.code, player, token, sayOnDevice]);

  const stop = useCallback(async () => {
    clearTimeout(fallbackTimer.current);
    waitingForServer.current = false;
    player.pause();
    setPreparing(false);
    setServerSpeaking(false);
    setDeviceSpeaking(false);
    await Speech.stop();
  }, [player]);

  useEffect(() => () => {
    clearTimeout(fallbackTimer.current);
    Speech.stop();
  }, []);

  return { preparing, speaking: deviceSpeaking || serverSpeaking, startDelayMs, say, stop };
}
