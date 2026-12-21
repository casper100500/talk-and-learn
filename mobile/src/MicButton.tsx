import { useEffect, useRef } from 'react';
import { Animated, Easing, Pressable, StyleSheet, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';

import { MicIcon, MicOffIcon } from './Icons';

export type MicMode = 'idle' | 'recording' | 'waiting';

const SIZE = 70;
const RING = 86;
const RING_WIDTH = 5;
const RING_RADIUS = (RING - RING_WIDTH) / 2;
const RING_LENGTH = 2 * Math.PI * RING_RADIUS;
const AnimatedCircle = Animated.createAnimatedComponent(Circle);

/**
 * The call's one round button, like a voice-chat app: tap the microphone to talk (it turns red
 * and waves move with your voice), tap again to send; while Mira answers it is crossed out.
 */
export function MicButton({ mode, level, label, timeLeft, thinking = false, onPress }: {
  mode: MicMode;
  /** Voice loudness 0..1 while recording. */
  level: number;
  /** Spoken by screen readers; not shown, to keep the call screen small. */
  label: string;
  /** Real-time talk, during a pause: the part (1..0) that is left before the answer is sent. */
  timeLeft?: number;
  /** The learner asked for time: the ring stays full. */
  thinking?: boolean;
  onPress: () => void;
}) {
  const pulse = useRef(new Animated.Value(0)).current;
  const voice = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    if (mode !== 'recording') {
      pulse.stopAnimation();
      pulse.setValue(0);
      return;
    }
    const loop = Animated.loop(Animated.timing(pulse, { toValue: 1, duration: 1400, easing: Easing.out(Easing.quad), useNativeDriver: true }));
    loop.start();
    return () => loop.stop();
  }, [mode, pulse]);

  useEffect(() => {
    Animated.timing(voice, { toValue: mode === 'recording' ? level : 0, duration: 120, useNativeDriver: true }).start();
  }, [level, mode, voice]);

  // The ring follows the time left without jumps between two readings of the microphone.
  const ring = useRef(new Animated.Value(1)).current;
  const pausing = timeLeft !== undefined || thinking;
  useEffect(() => {
    if (timeLeft === undefined) {
      ring.stopAnimation();
      ring.setValue(1);
      return;
    }
    Animated.timing(ring, { toValue: timeLeft, duration: 120, easing: Easing.linear, useNativeDriver: false }).start();
  }, [timeLeft, ring]);

  const wave = (delay: number) => ({
    opacity: pulse.interpolate({ inputRange: [0, 1], outputRange: [0.45, 0] }),
    transform: [{ scale: Animated.add(1 + delay, Animated.multiply(pulse, 0.7)) }],
  });
  const loud = {
    opacity: voice.interpolate({ inputRange: [0, 1], outputRange: [0.15, 0.5] }),
    transform: [{ scale: voice.interpolate({ inputRange: [0, 1], outputRange: [1.05, 1.55] }) }],
  };
  const color = mode === 'recording' ? '#FF3B30' : mode === 'waiting' ? '#3B3858' : '#7C5CFF';

  return (
    <View style={s.wrap}>
      <View style={s.stage}>
        {mode === 'recording' && pausing && (
          <View pointerEvents="none" style={s.countdown}>
            <Svg width={RING} height={RING}>
              <Circle cx={RING / 2} cy={RING / 2} r={RING_RADIUS} stroke="rgba(255,255,255,0.18)" strokeWidth={RING_WIDTH} fill="none" />
              <AnimatedCircle
                cx={RING / 2}
                cy={RING / 2}
                r={RING_RADIUS}
                stroke={thinking ? '#58CC02' : '#FFC93C'}
                strokeWidth={RING_WIDTH}
                strokeLinecap="round"
                fill="none"
                strokeDasharray={`${RING_LENGTH} ${RING_LENGTH}`}
                strokeDashoffset={ring.interpolate({ inputRange: [0, 1], outputRange: [RING_LENGTH, 0] })}
                transform={`rotate(-90 ${RING / 2} ${RING / 2})`}
              />
            </Svg>
          </View>
        )}
        {mode === 'recording' && !pausing && (
          <>
            <Animated.View pointerEvents="none" style={[s.ring, { backgroundColor: '#FF3B30' }, loud]} />
            <Animated.View pointerEvents="none" style={[s.ring, { borderColor: '#FF8A80', borderWidth: 3 }, wave(0)]} />
          </>
        )}
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={label}
          disabled={mode === 'waiting'}
          onPress={onPress}
          style={({ pressed }) => [s.button, { backgroundColor: color }, pressed && { transform: [{ scale: 0.94 }] }]}
        >
          {mode === 'waiting' ? <MicOffIcon size={30} color="#B9B4D6" /> : <MicIcon size={32} />}
        </Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { alignItems: 'center' },
  stage: { width: SIZE * 1.6, height: SIZE * 1.2, alignItems: 'center', justifyContent: 'center' },
  ring: { position: 'absolute', width: SIZE, height: SIZE, borderRadius: SIZE / 2 },
  countdown: { position: 'absolute', width: RING, height: RING },
  button: {
    width: SIZE, height: SIZE, borderRadius: SIZE / 2, alignItems: 'center', justifyContent: 'center',
    shadowColor: '#000', shadowOpacity: 0.35, shadowRadius: 8, shadowOffset: { width: 0, height: 3 }, elevation: 8,
  },
});
