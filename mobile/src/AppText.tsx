import * as SecureStore from 'expo-secure-store';
import { useSyncExternalStore } from 'react';
import { Text as NativeText, TextInput as NativeTextInput, TextInputProps, TextProps } from 'react-native';

/**
 * App-wide text size, chosen in Settings. Phones set up for people who see less well use a
 * large system font; the app's layout was made for normal sizes, so the learner can cap it:
 * - small: the app's own sizes, ignoring the phone's setting;
 * - medium: the phone's setting, but at most 15% larger (the default);
 * - large: at most 40% larger;
 * - phone: exactly the phone's setting.
 */
export type TextSize = 'small' | 'medium' | 'large' | 'phone';
export const TEXT_SIZES: TextSize[] = ['small', 'medium', 'large', 'phone'];
const KEY = 'textSize';
const LIMITS: Record<TextSize, { allowFontScaling: boolean; maxFontSizeMultiplier?: number }> = {
  small: { allowFontScaling: false },
  medium: { allowFontScaling: true, maxFontSizeMultiplier: 1.15 },
  large: { allowFontScaling: true, maxFontSizeMultiplier: 1.4 },
  phone: { allowFontScaling: true, maxFontSizeMultiplier: 0 },
};

let current: TextSize = 'medium';
const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function getTextSize(): TextSize {
  return current;
}

export function setTextSize(size: TextSize) {
  current = size;
  listeners.forEach((listener) => listener());
  SecureStore.setItemAsync(KEY, size).catch(() => undefined);
}

/** Read the saved choice once at start-up. */
export function loadTextSize() {
  SecureStore.getItemAsync(KEY)
    .then((saved) => {
      if (saved && TEXT_SIZES.includes(saved as TextSize) && saved !== current) {
        current = saved as TextSize;
        listeners.forEach((listener) => listener());
      }
    })
    .catch(() => undefined);
}

export function useTextSize(): TextSize {
  return useSyncExternalStore(subscribe, getTextSize);
}

/** React Native's Text with the learner's size limit; a prop set on one Text still wins. */
export function Text(props: TextProps) {
  return <NativeText {...LIMITS[useTextSize()]} {...props} />;
}

export function TextInput(props: TextInputProps) {
  return <NativeTextInput {...LIMITS[useTextSize()]} {...props} />;
}
