import { useEffect, useRef, useState } from 'react';
import { Animated, Easing } from 'react-native';
import Svg, { Circle, Ellipse, G, Path } from 'react-native-svg';

export type MiraState = 'idle' | 'listening' | 'thinking' | 'speaking';

const SKIN = '#F9B990';
const SKIN_SHADE = '#EFA17C';
const HAIR = '#43185C';
const HAIR_LIGHT = '#7A3C98';
const INK = '#2A1838';

function Eye({ cx, cy, blink, lookX, lookY, wide }: { cx: number; cy: number; blink: boolean; lookX: number; lookY: number; wide: boolean }) {
  const side = cx < 160 ? -1 : 1;
  if (blink) {
    return <Path d={`M${cx - 19} ${cy + 1} Q ${cx} ${cy + 12} ${cx + 19} ${cy + 1}`} stroke={INK} strokeWidth="5" strokeLinecap="round" fill="none" />;
  }
  const irisR = wide ? 13.5 : 12.5;
  return (
    <G>
      <Ellipse cx={cx} cy={cy} rx="19" ry="21" fill="#FFF" />
      <Ellipse cx={cx + lookX} cy={cy + 2 + lookY} rx={irisR} ry={irisR + 2} fill={INK} />
      <Circle cx={cx + lookX + 4} cy={cy - 4 + lookY} r="4.5" fill="#FFF" />
      <Circle cx={cx + lookX - 4} cy={cy + 7 + lookY} r="2" fill="#FFF" />
      <Path d={`M${cx - 21} ${cy - 3} Q ${cx} ${cy - 26} ${cx + 21} ${cy - 3}`} stroke={INK} strokeWidth="5" strokeLinecap="round" fill="none" />
      <Path d={`M${cx + side * 20} ${cy - 5} L ${cx + side * 29} ${cy - 13}`} stroke={INK} strokeWidth="4" strokeLinecap="round" />
    </G>
  );
}

function Mouth({ open }: { open: number }) {
  const depth = 206 + open * 22;
  return (
    <G>
      <Path d={`M134 196 Q 160 201 186 196 C 182 ${depth}, 138 ${depth}, 134 196 Z`} fill="#8A2B45" />
      {open > 0.2 && <Path d="M146 200 Q 160 203 174 200 L 173 203.5 Q 160 206 147 203.5 Z" fill="#FFF" />}
      <Ellipse cx="160" cy={198 + open * 13} rx={8 + open * 4} ry={2.5 + open * 4} fill="#F27D86" />
    </G>
  );
}

/** Illustrated tutor with blinking, glancing, breathing and lip movement while she talks. */
export function MiraAvatar({ state, size }: { state: MiraState; size: number }) {
  const breathe = useRef(new Animated.Value(0)).current;
  const [mouthOpen, setMouthOpen] = useState(0.55);
  const [blink, setBlink] = useState(false);
  const [glance, setGlance] = useState(0);

  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(breathe, { toValue: 1, duration: 1800, easing: Easing.inOut(Easing.sin), useNativeDriver: true }),
        Animated.timing(breathe, { toValue: 0, duration: 1800, easing: Easing.inOut(Easing.sin), useNativeDriver: true }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [breathe]);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const schedule = () => {
      timer = setTimeout(() => {
        setBlink(true);
        timer = setTimeout(() => { setBlink(false); schedule(); }, 130);
      }, 2200 + Math.random() * 2500);
    };
    schedule();
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    const positions = [0, 3, 0, -3];
    let index = 0;
    const timer = setInterval(() => { index = (index + 1) % positions.length; setGlance(positions[index] ?? 0); }, 1700);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (state !== 'speaking') {
      setMouthOpen(state === 'listening' ? 0.45 : state === 'thinking' ? 0.1 : 0.55);
      return;
    }
    const timer = setInterval(() => setMouthOpen(0.1 + Math.random() * 0.9), 110);
    return () => clearInterval(timer);
  }, [state]);

  const lookX = state === 'listening' ? 0 : state === 'thinking' ? 4 : glance;
  const lookY = state === 'thinking' ? -5 : 0;
  const tilt = state === 'listening' ? -3 : state === 'thinking' ? 2 : 0;

  return (
    <Animated.View
      accessibilityLabel={`Mira is ${state}`}
      style={{
        width: size,
        height: size * (380 / 320),
        transform: [
          { translateY: breathe.interpolate({ inputRange: [0, 1], outputRange: [3, -3] }) },
          { scaleY: breathe.interpolate({ inputRange: [0, 1], outputRange: [1, 1.012] }) },
        ],
      }}
    >
      <Svg width="100%" height="100%" viewBox="0 0 320 380">
        {/* Chair */}
        <Path d="M22 380 L22 292 Q22 236 84 232 L236 232 Q298 236 298 292 L298 380 Z" fill="#553A86" />
        <G transform={`rotate(${tilt} 160 250)`}>
          {/* Hair behind the head */}
          <Path d="M70 160 C 60 78, 112 38, 160 38 C 214 38, 264 78, 252 165 C 248 214, 262 248, 250 268 C 226 282, 202 264, 206 238 L 114 238 C 118 264, 94 282, 70 268 C 58 248, 72 214, 70 160 Z" fill={HAIR} />
        </G>
        {/* Neck and body */}
        <Path d="M138 210 L182 210 L184 268 Q160 280 136 268 Z" fill={SKIN_SHADE} />
        <Path d="M40 380 C 42 312, 80 272, 130 262 L 190 262 C 240 272, 278 312, 280 380 Z" fill="#EE5D50" />
        <Path d="M130 263 Q 160 284 190 263 L 206 380 L 114 380 Z" fill="#F7E4CE" />
        <Path d="M138 266 Q 160 286 182 266" stroke="#E8C9AE" strokeWidth="3" fill="none" />
        <Path d="M130 263 L 116 380" stroke="#D6463D" strokeWidth="7" strokeLinecap="round" />
        <Path d="M190 263 L 204 380" stroke="#D6463D" strokeWidth="7" strokeLinecap="round" />
        <Circle cx="212" cy="338" r="6" fill="#F6B39A" />
        <G transform={`rotate(${tilt} 160 250)`}>
          {/* Ears and hoops */}
          <Ellipse cx="88" cy="160" rx="12" ry="18" fill={SKIN_SHADE} />
          <Ellipse cx="232" cy="160" rx="12" ry="18" fill={SKIN_SHADE} />
          <Circle cx="86" cy="188" r="11" stroke="#F4C02E" strokeWidth="5" fill="none" />
          <Circle cx="234" cy="188" r="11" stroke="#F4C02E" strokeWidth="5" fill="none" />
          {/* Face */}
          <Path d="M88 140 C 88 90, 120 68, 160 68 C 200 68, 232 90, 232 140 C 232 200, 200 234, 160 234 C 120 234, 88 200, 88 140 Z" fill={SKIN} />
          {/* Fringe */}
          <Path d="M84 152 C 74 80, 120 50, 168 50 C 216 50, 250 86, 238 152 C 232 122, 216 98, 198 90 C 172 108, 132 112, 102 110 C 92 122, 87 136, 84 152 Z" fill={HAIR} />
          <Path d="M112 70 C 136 56, 176 54, 202 64" stroke={HAIR_LIGHT} strokeWidth="7" strokeLinecap="round" fill="none" opacity="0.8" />
          {/* Brows */}
          <Path d={`M110 ${state === 'listening' ? 118 : 121} Q 128 ${state === 'listening' ? 106 : 110} 146 119`} stroke={HAIR} strokeWidth="7" strokeLinecap="round" fill="none" />
          <Path d={`M174 119 Q 192 ${state === 'listening' ? 106 : 110} 210 ${state === 'listening' ? 118 : 121}`} stroke={HAIR} strokeWidth="7" strokeLinecap="round" fill="none" />
          <Eye cx={128} cy={150} blink={blink} lookX={lookX} lookY={lookY} wide={state === 'listening'} />
          <Eye cx={192} cy={150} blink={blink} lookX={lookX} lookY={lookY} wide={state === 'listening'} />
          <Ellipse cx="160" cy="178" rx="6" ry="8" fill="#EE9670" />
          <Ellipse cx="110" cy="188" rx="15" ry="9" fill="#F38B7E" opacity="0.45" />
          <Ellipse cx="210" cy="188" rx="15" ry="9" fill="#F38B7E" opacity="0.45" />
          <Mouth open={mouthOpen} />
        </G>
      </Svg>
    </Animated.View>
  );
}
