import { useEffect, useRef } from 'react';
import { Animated, Easing, View } from 'react-native';

import { styles } from './theme';

export type MiraState = 'idle' | 'listening' | 'thinking' | 'speaking';

export function MiraAvatar({ state }: { state: MiraState }) {
  const bob = useRef(new Animated.Value(0)).current;
  const blink = useRef(new Animated.Value(1)).current;
  const glance = useRef(new Animated.Value(0)).current;
  const mouth = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    const bobAnimation = Animated.loop(
      Animated.sequence([
        Animated.timing(bob, { toValue: 1, duration: 1600, easing: Easing.inOut(Easing.sin), useNativeDriver: true }),
        Animated.timing(bob, { toValue: 0, duration: 1600, easing: Easing.inOut(Easing.sin), useNativeDriver: true }),
      ]),
    );
    bobAnimation.start();
    return () => bobAnimation.stop();
  }, [bob]);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const scheduleBlink = () => {
      timer = setTimeout(() => {
        if (cancelled) return;
        Animated.sequence([
          Animated.timing(blink, { toValue: 0.08, duration: 80, useNativeDriver: true }),
          Animated.timing(blink, { toValue: 1, duration: 110, useNativeDriver: true }),
        ]).start(scheduleBlink);
      }, 2200 + Math.random() * 2200);
    };
    scheduleBlink();
    return () => { cancelled = true; clearTimeout(timer); };
  }, [blink]);

  useEffect(() => {
    const glanceAnimation = Animated.loop(
      Animated.sequence([
        Animated.delay(900),
        Animated.timing(glance, { toValue: 1, duration: 500, useNativeDriver: true }),
        Animated.delay(700),
        Animated.timing(glance, { toValue: -1, duration: 700, useNativeDriver: true }),
        Animated.delay(700),
        Animated.timing(glance, { toValue: 0, duration: 500, useNativeDriver: true }),
      ]),
    );
    glanceAnimation.start();
    return () => glanceAnimation.stop();
  }, [glance]);

  useEffect(() => {
    mouth.stopAnimation();
    if (state !== 'speaking') {
      mouth.setValue(0);
      return;
    }
    const mouthAnimation = Animated.loop(
      Animated.sequence([
        Animated.timing(mouth, { toValue: 1, duration: 130, useNativeDriver: false }),
        Animated.timing(mouth, { toValue: 0.25, duration: 100, useNativeDriver: false }),
        Animated.timing(mouth, { toValue: 0.75, duration: 150, useNativeDriver: false }),
        Animated.timing(mouth, { toValue: 0.05, duration: 120, useNativeDriver: false }),
      ]),
    );
    mouthAnimation.start();
    return () => mouthAnimation.stop();
  }, [mouth, state]);

  const pupilShift = glance.interpolate({ inputRange: [-1, 1], outputRange: [-4, 4] });
  const mouthHeight = mouth.interpolate({ inputRange: [0, 1], outputRange: [5, 24] });
  const mouthWidth = mouth.interpolate({ inputRange: [0, 1], outputRange: [38, 27] });

  return (
    <Animated.View
      accessibilityLabel={`Mira is ${state}`}
      style={[
        styles.miraAvatar,
        { transform: [{ translateY: bob.interpolate({ inputRange: [0, 1], outputRange: [2, -3] }) }] },
      ]}
    >
      <View style={styles.miraHairBack} />
      <View style={styles.miraNeck} />
      <View style={[styles.miraBody, state === 'listening' && styles.miraBodyListening]} />
      <View style={styles.miraFace}>
        <View style={styles.miraHairTop} />
        <View style={styles.miraBrows}>
          <View style={styles.miraBrow} /><View style={styles.miraBrow} />
        </View>
        <View style={styles.miraEyes}>
          {[0, 1].map((eye) => (
            <Animated.View key={eye} style={[styles.miraEye, { transform: [{ scaleY: blink }] }]}>
              <Animated.View style={[styles.miraPupil, { transform: [{ translateX: pupilShift }] }]} />
            </Animated.View>
          ))}
        </View>
        <View style={styles.miraNose} />
        <Animated.View style={[styles.miraMouth, { height: mouthHeight, width: mouthWidth }]} />
        <View style={styles.miraCheekLeft} /><View style={styles.miraCheekRight} />
      </View>
      {state === 'thinking' && <View style={styles.thinkingDots}><View style={styles.thinkingDot} /><View style={styles.thinkingDot} /><View style={styles.thinkingDot} /></View>}
      {state === 'listening' && <View style={styles.listeningRing} />}
    </Animated.View>
  );
}
