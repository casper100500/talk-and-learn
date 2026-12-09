import * as SecureStore from 'expo-secure-store';

/** How fast Mira speaks, chosen in Settings; kept on this phone. */
export type VoiceSpeed = 'slower' | 'normal' | 'faster';
export const VOICE_SPEEDS: VoiceSpeed[] = ['slower', 'normal', 'faster'];
/** Rates for the phone's own voice (used only if the PC voice does not start). */
export const VOICE_RATES: Record<VoiceSpeed, number> = { slower: 0.8, normal: 1.0, faster: 1.15 };
const KEY = 'voiceSpeed';

let current: VoiceSpeed = 'normal';

export function getVoiceSpeed(): VoiceSpeed {
  return current;
}

export function setVoiceSpeed(speed: VoiceSpeed) {
  current = speed;
  SecureStore.setItemAsync(KEY, speed).catch(() => undefined);
}

export function loadVoiceSpeed() {
  SecureStore.getItemAsync(KEY)
    .then((saved) => { if (saved && VOICE_SPEEDS.includes(saved as VoiceSpeed)) current = saved as VoiceSpeed; })
    .catch(() => undefined);
}
