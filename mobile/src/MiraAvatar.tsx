import { useEffect, useState } from 'react';
import { Image, StyleSheet, View } from 'react-native';

export type MiraState = 'idle' | 'listening' | 'thinking' | 'speaking';

// Scene artwork comes from the approved prototype; overlays are cut from the same picture.
// All boxes are in pixels of mira_scene.jpg (852 x 1418).
const SCENE = { width: 852, height: 1418 };
const MOUTH_BOX = { x: 385, y: 920, width: 115, height: 88 };
const EYES_BOX = { x: 262, y: 764, width: 332, height: 130 };
// How far Mira is moved up, as a share of the stage height, so her face clears the subtitles.
const LIFT = 0.13;

const scene = require('../assets/tutor/mira_scene.jpg');
const eyesClosed = require('../assets/tutor/eyes_closed.png');
const mouthFrames = {
  closed: require('../assets/tutor/mouth_closed.png'),
  small: require('../assets/tutor/mouth_small.png'),
  half: require('../assets/tutor/mouth_half.png'),
} as const;

type Mouth = keyof typeof mouthFrames | 'open';
const talkingShapes: Mouth[] = ['closed', 'small', 'half', 'open', 'half', 'small'];

function useMouth(state: MiraState): Mouth {
  const [mouth, setMouth] = useState<Mouth>('closed');

  useEffect(() => {
    // Lips only move while Mira talks; otherwise she rests with a closed smile.
    if (state !== 'speaking') {
      setMouth('closed');
      return;
    }
    let previous: Mouth = 'closed';
    const timer = setInterval(() => {
      let next = previous;
      while (next === previous) next = talkingShapes[Math.floor(Math.random() * talkingShapes.length)] ?? 'half';
      previous = next;
      setMouth(next);
    }, 115);
    return () => clearInterval(timer);
  }, [state]);

  return mouth;
}

function useBlink(): boolean {
  const [closed, setClosed] = useState(false);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    const schedule = () => {
      timer = setTimeout(() => {
        setClosed(true);
        timer = setTimeout(() => { setClosed(false); schedule(); }, 140);
      }, 2500 + Math.random() * 3000);
    };
    schedule();
    return () => clearTimeout(timer);
  }, []);

  return closed;
}

/**
 * Full-stage tutor scene. The body never moves; only the mouth (while talking)
 * and the eyelids (blinking) change, by swapping pre-cut frames over the picture.
 */
export function MiraAvatar({ state, width, height }: { state: MiraState; width: number; height: number }) {
  const mouth = useMouth(state);
  const blink = useBlink();

  // Cover the stage at the picture's own size, then lift it: the strip left free at the bottom
  // shows the bottom of the picture mirrored (her jacket goes on), behind subtitles and controls.
  const scale = Math.max(width / SCENE.width, height / SCENE.height);
  const lift = Math.round(height * LIFT);
  const frame = {
    width: SCENE.width * scale,
    height: SCENE.height * scale,
    left: (width - SCENE.width * scale) / 2,
    top: height - SCENE.height * scale - lift,
  };
  const place = (box: typeof MOUTH_BOX) => ({
    position: 'absolute' as const,
    left: box.x * scale,
    top: box.y * scale,
    width: box.width * scale,
    height: box.height * scale,
  });

  return (
    <View accessibilityLabel={`Mira is ${state}`} style={[StyleSheet.absoluteFill, { overflow: 'hidden' }]}>
      <Image
        source={scene}
        fadeDuration={0}
        style={{ position: 'absolute', left: frame.left, top: frame.top + frame.height, width: frame.width, height: frame.height, transform: [{ scaleY: -1 }] }}
      />
      <View style={[{ position: 'absolute' }, frame]}>
        <Image source={scene} style={{ width: frame.width, height: frame.height }} fadeDuration={0} />
        {(Object.keys(mouthFrames) as (keyof typeof mouthFrames)[]).map((key) => (
          <Image key={key} source={mouthFrames[key]} fadeDuration={0} style={[place(MOUTH_BOX), { opacity: mouth === key ? 1 : 0 }]} />
        ))}
        <Image source={eyesClosed} fadeDuration={0} style={[place(EYES_BOX), { opacity: blink ? 1 : 0 }]} />
      </View>
    </View>
  );
}
