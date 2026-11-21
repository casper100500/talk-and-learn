import { useAudioPlayer, useAudioPlayerStatus } from 'expo-audio';
import * as Speech from 'expo-speech';
import { useCallback, useEffect, useRef, useState } from 'react';

import { apiUrl } from './api';
import { PracticeLanguage } from './languages';

// If the server voice has not started by then, fall back to the phone's voice.
const SERVER_START_TIMEOUT_MS = 12000;

/**
 * Mira's voice for one call.
 * - 'device' languages use the phone's text-to-speech (good for English).
 * - 'server' languages stream a native neural voice from the backend (French, German),
 *   because phones without that voice installed read the text with an English accent.
 */
export function useMiraVoice(language: PracticeLanguage, token: string) {
  const player = useAudioPlayer(null);
  const status = useAudioPlayerStatus(player);
  const [deviceSpeaking, setDeviceSpeaking] = useState(false);
  const [serverSpeaking, setServerSpeaking] = useState(false);
  const started = useRef(false);
  const fallbackTimer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const sayOnDevice = useCallback((text: string) => {
    Speech.speak(text, {
      language: language.speechLocale,
      rate: 0.92,
      onStart: () => setDeviceSpeaking(true),
      onDone: () => setDeviceSpeaking(false),
      onStopped: () => setDeviceSpeaking(false),
      onError: () => setDeviceSpeaking(false),
    });
  }, [language.speechLocale]);

  // Track the server clip: it counts as speaking from the request until playback ends.
  useEffect(() => {
    if (!serverSpeaking) return;
    if (status.playing) started.current = true;
    if (status.didJustFinish || (started.current && !status.playing && !status.isBuffering)) {
      clearTimeout(fallbackTimer.current);
      setServerSpeaking(false);
    }
  }, [serverSpeaking, status.playing, status.didJustFinish, status.isBuffering]);

  const say = useCallback((text: string) => {
    if (language.voice === 'device') {
      setDeviceSpeaking(true);
      sayOnDevice(text);
      return;
    }
    started.current = false;
    setServerSpeaking(true);
    const query = `language=${language.code}&text=${encodeURIComponent(text)}`;
    player.replace({ uri: apiUrl(`/tutor/speech/?${query}`), headers: { Authorization: `Token ${token}` } });
    player.play();
    clearTimeout(fallbackTimer.current);
    fallbackTimer.current = setTimeout(() => {
      if (started.current) return;
      player.pause();
      setServerSpeaking(false);
      sayOnDevice(text);
    }, SERVER_START_TIMEOUT_MS);
  }, [language.voice, language.code, player, token, sayOnDevice]);

  const stop = useCallback(async () => {
    clearTimeout(fallbackTimer.current);
    player.pause();
    setServerSpeaking(false);
    setDeviceSpeaking(false);
    await Speech.stop();
  }, [player]);

  useEffect(() => () => {
    clearTimeout(fallbackTimer.current);
    Speech.stop();
  }, []);

  return { speaking: deviceSpeaking || serverSpeaking, say, stop };
}
