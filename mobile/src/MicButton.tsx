import { useEffect, useRef } from 'react';
import { ActivityIndicator, Animated, Easing, Pressable, StyleSheet, View } from 'react-native';
import { Text } from './AppText';

import { MicIcon, MicOffIcon } from './Icons';

export type MicMode = 'idle' | 'recording' | 'waiting';

const SIZE = 84;

/**
 * The call's one round button, like a voice-chat app: tap the microphone to talk (it turns red
 * and waves move with your voice), tap again to send; while Mira answers it is crossed out.
 */
export function MicButton({ mode, level, label, busy, onPress }: {
  mode: MicMode;
  /** Voice loudness 0..1 while recording. */
  level: number;
  label: string;
  /** Show a small spinner under the crossed microphone (text or review being prepared). */
  busy?: boolean;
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
        {mode === 'recording' && (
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
          {mode === 'waiting' ? <MicOffIcon size={36} color="#B9B4D6" /> : <MicIcon size={38} />}
        </Pressable>
      </View>
      <View style={s.labelRow}>
        {busy ? <ActivityIndicator size="small" color="#C9B8F2" /> : null}
        <Text style={[s.label, mode === 'recording' && { color: '#FF8A80' }]}>{label}</Text>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { alignItems: 'center', gap: 8 },
  stage: { width: SIZE * 1.8, height: SIZE * 1.35, alignItems: 'center', justifyContent: 'center' },
  ring: { position: 'absolute', width: SIZE, height: SIZE, borderRadius: SIZE / 2 },
  button: {
    width: SIZE, height: SIZE, borderRadius: SIZE / 2, alignItems: 'center', justifyContent: 'center',
    shadowColor: '#000', shadowOpacity: 0.35, shadowRadius: 8, shadowOffset: { width: 0, height: 3 }, elevation: 8,
  },
  labelRow: { flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 20 },
  label: { color: '#C9B8F2', fontSize: 13, fontWeight: '800', letterSpacing: 1 },
});
