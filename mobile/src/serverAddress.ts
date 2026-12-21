import { Image } from 'react-native';

/**
 * In development the app and the backend run on the same PC, which can have several addresses
 * (home Wi-Fi, Tailscale). Use the one this phone opened the app from, so every address works.
 * A built app has no development server and keeps the address it was built with.
 */
export function serverAddress(configured: string): string {
  if (!__DEV__) return configured;
  const asset = Image.resolveAssetSource(require('../assets/tutor/eyes_closed.png'))?.uri ?? '';
  const openedFrom = asset.match(/^https?:\/\/(\d+\.\d+\.\d+\.\d+)(?=[:/])/)?.[1];
  if (!openedFrom || openedFrom === '127.0.0.1') return configured;
  return configured.replace(/^(https?:\/\/)\d+\.\d+\.\d+\.\d+(?=[:/])/, `$1${openedFrom}`);
}
