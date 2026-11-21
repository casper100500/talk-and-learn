import Svg, { ClipPath, Defs, Path, Rect } from 'react-native-svg';

import { LanguageCode } from './languages';

/** Flags drawn as vectors so they look the same on every phone (emoji flags vary by device). */
export function Flag({ code, width = 64 }: { code: LanguageCode; width?: number }) {
  const height = (width * 2) / 3;
  if (code === 'fr') {
    return (
      <Svg width={width} height={height} viewBox="0 0 3 2">
        <Rect width="1" height="2" fill="#0055A4" />
        <Rect x="1" width="1" height="2" fill="#FFFFFF" />
        <Rect x="2" width="1" height="2" fill="#EF4135" />
      </Svg>
    );
  }
  if (code === 'de') {
    return (
      <Svg width={width} height={height} viewBox="0 0 5 3">
        <Rect width="5" height="1" fill="#000000" />
        <Rect y="1" width="5" height="1" fill="#DD0000" />
        <Rect y="2" width="5" height="1" fill="#FFCE00" />
      </Svg>
    );
  }
  // United Kingdom (Union Jack, 2:1 artwork filling the 3:2 frame)
  return (
    <Svg width={width} height={height} viewBox="0 0 60 30" preserveAspectRatio="xMidYMid slice">
      <Defs>
        <ClipPath id="uk-diag"><Path d="M30,15 h30 v15 z v15 h-30 z h-30 v-15 z v-15 h30 z" /></ClipPath>
      </Defs>
      <Rect width="60" height="30" fill="#012169" />
      <Path d="M0,0 L60,30 M60,0 L0,30" stroke="#FFFFFF" strokeWidth="6" />
      <Path d="M0,0 L60,30 M60,0 L0,30" stroke="#C8102E" strokeWidth="4" clipPath="url(#uk-diag)" />
      <Path d="M30,0 v30 M0,15 h60" stroke="#FFFFFF" strokeWidth="10" />
      <Path d="M30,0 v30 M0,15 h60" stroke="#C8102E" strokeWidth="6" />
    </Svg>
  );
}
