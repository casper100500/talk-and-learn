import Svg, { Path, Rect } from 'react-native-svg';

export function CloseIcon({ size = 22, color = '#FFF' }: { size?: number; color?: string }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      <Path d="M5 5 L19 19 M19 5 L5 19" stroke={color} strokeWidth="2.8" strokeLinecap="round" />
    </Svg>
  );
}

export function BoltIcon({ size = 20 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      <Path d="M13.5 2 L4 14 H11 L9.5 22 L20 9.5 H13 Z" fill="#FFC531" />
    </Svg>
  );
}

export function MicIcon({ size = 30, color = '#FFF' }: { size?: number; color?: string }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      <Rect x="8.5" y="2" width="7" height="12.5" rx="3.5" fill={color} />
      <Path d="M5 11 A7 7 0 0 0 19 11 M12 18 V22 M8 22 H16" stroke={color} strokeWidth="2.2" strokeLinecap="round" fill="none" />
    </Svg>
  );
}

/** Classic "end call" handset, tilted down. */
export function HangUpIcon({ size = 34, color = '#FFF' }: { size?: number; color?: string }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      <Path
        d="M12 9c-1.6 0-3.15.25-4.6.72v3.1c0 .39-.23.74-.56.9-.98.49-1.87 1.12-2.66 1.85-.18.18-.43.28-.7.28-.28 0-.53-.11-.71-.29L.29 13.08a.996.996 0 0 1 0-1.41C3.34 8.78 7.46 7 12 7s8.66 1.78 11.71 4.67c.18.18.29.43.29.71 0 .28-.11.53-.29.71l-2.48 2.48c-.18.18-.43.29-.71.29-.27 0-.52-.11-.7-.28a11.27 11.27 0 0 0-2.67-1.85.996.996 0 0 1-.56-.9v-3.1C15.15 9.25 13.6 9 12 9z"
        fill={color}
        transform="translate(0 2)"
      />
    </Svg>
  );
}

export function StopIcon({ size = 30 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      <Path d="M12 1 A11 11 0 1 1 11.99 1 Z" fill="#FFF" />
      <Rect x="8" y="8" width="8" height="8" rx="1.5" fill="#E8414F" />
    </Svg>
  );
}
