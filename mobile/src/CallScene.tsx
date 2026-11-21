import { StyleSheet } from 'react-native';
import Svg, { Circle, Defs, Ellipse, G, Line, LinearGradient, Path, RadialGradient, Rect, Stop } from 'react-native-svg';

const leaves = [
  { x: 372, y: 150, r: -30 }, { x: 352, y: 196, r: 25 }, { x: 376, y: 240, r: -20 },
  { x: 346, y: 288, r: 30 }, { x: 370, y: 330, r: -25 }, { x: 342, y: 378, r: 35 },
  { x: 362, y: 424, r: -15 }, { x: 338, y: 468, r: 20 },
];

const buildings = [
  { x: 262, w: 34, h: 150 }, { x: 302, w: 28, h: 210 }, { x: 336, w: 40, h: 120 }, { x: 380, w: 30, h: 180 },
];

/** Cosy evening study behind Mira, drawn in vectors so it scales to any phone. */
export function CallScene() {
  return (
    <Svg style={StyleSheet.absoluteFill} viewBox="0 0 400 820" preserveAspectRatio="xMidYMid slice">
      <Defs>
        <LinearGradient id="wall" x1="0" y1="0" x2="0" y2="1">
          <Stop offset="0" stopColor="#2C2360" />
          <Stop offset="1" stopColor="#7A58A8" />
        </LinearGradient>
        <LinearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
          <Stop offset="0" stopColor="#3A3380" />
          <Stop offset="1" stopColor="#B486D0" />
        </LinearGradient>
        <RadialGradient id="glow" cx="50%" cy="50%" r="50%">
          <Stop offset="0" stopColor="#FFC56B" stopOpacity="0.75" />
          <Stop offset="1" stopColor="#FFC56B" stopOpacity="0" />
        </RadialGradient>
      </Defs>

      <Rect x="0" y="0" width="400" height="820" fill="url(#wall)" />

      {/* Window with a night skyline */}
      <Rect x="250" y="190" width="170" height="470" fill="url(#sky)" />
      <Ellipse cx="300" cy="300" rx="34" ry="10" fill="#C79BE0" opacity="0.45" />
      <Ellipse cx="360" cy="270" rx="26" ry="8" fill="#C79BE0" opacity="0.35" />
      {buildings.map((b) => (
        <G key={b.x}>
          <Rect x={b.x} y={660 - b.h} width={b.w} height={b.h} fill="#4B3C8C" />
          {Array.from({ length: Math.floor(b.h / 30) }).map((_, row) => (
            <G key={row}>
              <Rect x={b.x + 6} y={660 - b.h + 12 + row * 30} width="7" height="9" fill={row % 3 === 1 ? '#6A5AA8' : '#FFD46B'} />
              <Rect x={b.x + b.w - 13} y={660 - b.h + 12 + row * 30} width="7" height="9" fill={row % 2 ? '#FFD46B' : '#6A5AA8'} />
            </G>
          ))}
        </G>
      ))}
      <Rect x="250" y="190" width="170" height="470" fill="none" stroke="#2A1F55" strokeWidth="12" />
      <Line x1="336" y1="190" x2="336" y2="660" stroke="#2A1F55" strokeWidth="9" />
      <Line x1="250" y1="420" x2="420" y2="420" stroke="#2A1F55" strokeWidth="9" />

      {/* Picture frame */}
      <Rect x="18" y="150" width="92" height="112" rx="4" fill="#EBDDF3" stroke="#5A3F86" strokeWidth="8" />
      <Path d="M28 248 L56 200 L74 226 L86 212 L102 248 Z" fill="#D98AB6" />
      <Circle cx="84" cy="184" r="9" fill="#F4B8CF" />

      {/* Bookshelf */}
      <Rect x="-10" y="300" width="128" height="10" fill="#7A4E3A" />
      <Rect x="-10" y="420" width="128" height="10" fill="#7A4E3A" />
      <Rect x="110" y="300" width="10" height="130" fill="#6A4232" />
      <Rect x="2" y="330" width="18" height="90" rx="2" fill="#6C4BB0" />
      <Rect x="22" y="342" width="16" height="78" rx="2" fill="#8E67D0" />
      <Rect x="40" y="324" width="20" height="96" rx="2" fill="#F29B38" />
      <Rect x="62" y="346" width="15" height="74" rx="2" fill="#5B3E9E" />
      <Rect x="80" y="338" width="18" height="82" rx="2" fill="#9A7AD8" transform="rotate(8 89 420)" />

      {/* Desk, lamp and pencil cup */}
      <Circle cx="46" cy="600" r="130" fill="url(#glow)" />
      <Rect x="-10" y="668" width="150" height="16" rx="4" fill="#9A6A48" />
      <Rect x="-10" y="684" width="140" height="140" fill="#6E4A36" />
      <Path d="M0 560 L40 520 L86 560 Z" fill="#2E2652" />
      <Rect x="38" y="560" width="6" height="108" fill="#2E2652" />
      <Ellipse cx="43" cy="562" rx="30" ry="6" fill="#FFE2A0" />
      <Rect x="88" y="628" width="28" height="40" rx="4" fill="#5B4A8A" />
      <Line x1="96" y1="628" x2="92" y2="606" stroke="#F29B38" strokeWidth="4" strokeLinecap="round" />
      <Line x1="104" y1="628" x2="106" y2="602" stroke="#8BCB6A" strokeWidth="4" strokeLinecap="round" />
      <Line x1="110" y1="628" x2="116" y2="608" stroke="#EF5B63" strokeWidth="4" strokeLinecap="round" />

      {/* Hanging plant */}
      <Path d="M340 90 L400 90 L394 140 L346 140 Z" fill="#E8D5C4" />
      <Path d="M362 140 C 380 220, 336 300, 360 380 S 340 460, 344 500" stroke="#4E8A3F" strokeWidth="4" fill="none" />
      {leaves.map((leaf, index) => (
        <Ellipse
          key={index}
          cx={leaf.x}
          cy={leaf.y}
          rx="15"
          ry="23"
          fill={index % 2 ? '#6AAE52' : '#8BCB6A'}
          transform={`rotate(${leaf.r} ${leaf.x} ${leaf.y})`}
        />
      ))}
    </Svg>
  );
}
