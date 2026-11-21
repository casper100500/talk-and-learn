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

export function StopIcon({ size = 30 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      <Path d="M12 1 A11 11 0 1 1 11.99 1 Z" fill="#FFF" />
      <Rect x="8" y="8" width="8" height="8" rx="1.5" fill="#E8414F" />
    </Svg>
  );
}
