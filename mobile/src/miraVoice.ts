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
 * A line can be spoken in one piece (say) or sentence by sentence while the AI is still
 * writing it (begin, add for each sentence, end).
 *
 * `preparing` covers every wait without sound (the AI, server synthesis, the gap before the
 * next sentence); `speaking` is true only while audio is actually playing, so the avatar's
 * mouth and the sound-wave cue match what the learner hears.
 * `starting` and `pausing` split `preparing`: the wait for a line's first sound, and the short
 * gap between two of its sentences, when the screen must stay as it is.
 */
export function useMiraVoice(language: PracticeLanguage, token: string) {
  const player = useAudioPlayer(null, { updateInterval: STATUS_INTERVAL_MS });
  const status = useAudioPlayerStatus(player);
  // active: a line is being spoken or more of it may come. audible: sound is playing now.
  const [active, setActive] = useState(false);
  const [audible, setAudible] = useState(false);
  // How long the last line took from its start to the first sound, for the call screen.
  const [startDelayMs, setStartDelayMs] = useState<number>();
  const line = useRef({
    id: 0, // changes with every new line and every stop, so late callbacks are ignored
    open: false, // more sentences may come
    askedAt: 0,
    started: false, // the first sound was heard
    onDevice: 0, // sentences given to the phone's voice and not finished
    queue: [] as string[], // sentences waiting for the server voice
    clip: undefined as string | undefined, // the sentence the server voice is on
    clipAudible: false,
    fallback: false, // the server voice failed: the phone's voice finishes the line
  });
  const fallbackTimer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const heard = useCallback(() => {
    if (!line.current.started) {
      line.current.started = true;
      setStartDelayMs(Date.now() - line.current.askedAt);
    }
    setAudible(true);
  }, []);

  /** Nothing playing, nothing waiting and nothing more to come: the line is over. */
  const settle = useCallback(() => {
    const state = line.current;
    if (state.onDevice > 0 || state.clip !== undefined) return;
    setAudible(false);
    if (!state.open && state.queue.length === 0) setActive(false);
  }, []);

  const sayOnDevice = useCallback((text: string) => {
    const id = line.current.id;
    const mine = () => line.current.id === id;
    const finished = () => {
      if (!mine()) return;
      line.current.onDevice -= 1;
      settle();
    };
    line.current.onDevice += 1;
    // The phone keeps its own queue: a second sentence starts when the first is done.
    Speech.speak(text, {
      language: language.speechLocale,
      rate: VOICE_RATES[getVoiceSpeed()],
      onStart: () => { if (mine()) heard(); },
      onDone: finished,
      onStopped: finished,
      onError: finished,
    });
  }, [language.speechLocale, heard, settle]);

  /** Server voice: start the next waiting sentence when no clip is playing. */
  const playNext = useCallback(() => {
    const state = line.current;
    if (state.clip !== undefined) return;
    const text = state.queue.shift();
    if (text === undefined) {
      settle();
      return;
    }
    const id = state.id;
    state.clip = text;
    state.clipAudible = false;
    const query = `language=${language.code}&speed=${getVoiceSpeed()}&text=${encodeURIComponent(text)}`;
    player.replace({ uri: apiUrl(`/tutor/speech/?${query}`), headers: { Authorization: `Token ${token}` } });
    player.play();
    clearTimeout(fallbackTimer.current);
    fallbackTimer.current = setTimeout(() => {
      // No sound from the server: the phone's voice says this sentence and the rest.
      if (line.current.id !== id || line.current.clip !== text || line.current.clipAudible) return;
      player.pause();
      const rest = [text, ...line.current.queue];
      line.current.clip = undefined;
      line.current.queue = [];
      line.current.fallback = true;
      rest.forEach(sayOnDevice);
    }, SERVER_START_TIMEOUT_MS);
  }, [language.code, player, token, sayOnDevice, settle]);

  // Server clip: it is heard when playback really moves, and over when it stops.
  useEffect(() => {
    const state = line.current;
    if (state.clip === undefined) return;
    const moving = status.playing && !status.isBuffering && status.currentTime > 0;
    if (!state.clipAudible && moving) {
      state.clipAudible = true;
      clearTimeout(fallbackTimer.current);
      heard();
    } else if (state.clipAudible && (status.didJustFinish || (!status.playing && !status.isBuffering))) {
      state.clip = undefined;
      setAudible(false);
      playNext();
    }
  }, [status.playing, status.didJustFinish, status.isBuffering, status.currentTime, heard, playNext]);

  const silence = useCallback(() => {
    clearTimeout(fallbackTimer.current);
    line.current = { ...line.current, id: line.current.id + 1, open: false, onDevice: 0, queue: [], clip: undefined, clipAudible: false, fallback: false };
    player.pause();
    setAudible(false);
  }, [player]);

  /** A new line starts; its sentences follow with add(), and end() says it is complete. */
  const begin = useCallback(() => {
    const phoneWasSpeaking = line.current.onDevice > 0;
    silence();
    if (phoneWasSpeaking) Speech.stop();
    line.current.open = true;
    line.current.started = false;
    line.current.askedAt = Date.now();
    setStartDelayMs(undefined);
    setActive(true);
  }, [silence]);

  const add = useCallback((text: string) => {
    const state = line.current;
    if (!state.open || !text.trim()) return; // stopped in the meantime
    if (language.voice === 'device' || state.fallback) {
      sayOnDevice(text);
      return;
    }
    state.queue.push(text);
    playNext();
  }, [language.voice, sayOnDevice, playNext]);

  const end = useCallback(() => {
    line.current.open = false;
    settle();
  }, [settle]);

  const say = useCallback((text: string) => {
    begin();
    add(text);
    end();
  }, [begin, add, end]);

  const stop = useCallback(async () => {
    silence();
    setActive(false);
    await Speech.stop();
  }, [silence]);

  useEffect(() => () => {
    clearTimeout(fallbackTimer.current);
    Speech.stop();
  }, []);

  const preparing = active && !audible;
  const begun = startDelayMs !== undefined;
  return { preparing, starting: preparing && !begun, pausing: preparing && begun, speaking: audible, startDelayMs, say, begin, add, end, stop };
}
