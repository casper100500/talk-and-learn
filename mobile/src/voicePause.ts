import * as SecureStore from 'expo-secure-store';

/** Real-time talk: how long the learner may be silent before the answer is sent. Kept on this phone. */
export type VoicePause = 'short' | 'normal' | 'long';
export const VOICE_PAUSES: VoicePause[] = ['short', 'normal', 'long'];
export const PAUSE_MS: Record<VoicePause, number> = { short: 1500, normal: 2500, long: 4000 };
const KEY = 'voicePause';

let current: VoicePause = 'normal';

export function getVoicePause(): VoicePause {
  return current;
}

export function setVoicePause(pause: VoicePause) {
  current = pause;
  SecureStore.setItemAsync(KEY, pause).catch(() => undefined);
}

export function loadVoicePause() {
  SecureStore.getItemAsync(KEY)
    .then((saved) => { if (saved && VOICE_PAUSES.includes(saved as VoicePause)) current = saved as VoicePause; })
    .catch(() => undefined);
}
