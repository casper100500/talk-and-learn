import { AudioModule, RecordingPresets, setAudioModeAsync, useAudioPlayer, useAudioRecorder, useAudioRecorderState } from 'expo-audio';
import { File } from 'expo-file-system';
import * as SecureStore from 'expo-secure-store';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Animated, Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api, apiForm } from './api';
import { BoltIcon, CloseIcon, HangUpIcon, MicIcon, StopIcon } from './Icons';
import { MiraAvatar, MiraState } from './MiraAvatar';
import { useMiraVoice } from './miraVoice';
import { CallReview } from './CallReview';
import { styles } from './theme';
import { Flag } from './Flag';
import { PracticeLanguage } from './languages';
import { ModelPicker, modelLabel } from './ModelPicker';
import { ScoreScreen } from './ScoreScreen';
import { ChatMessage, ChatModels, ConversationFeedback, ConversationScore, CallStart, FinishedConversation, Transcript, VoiceReply } from './types';

export type Review = { feedback: ConversationFeedback; score: ConversationScore | null; messages: ChatMessage[] };

const SUBTITLES_KEY = 'callSubtitles';
const MODEL_KEY = 'chatModel';
// Subtitles sit above the hang-up button (CAPTION_BOTTOM from the stage bottom) and stop
// below the "Your turn" cue (which ends CUE_BOTTOM below the safe-area top).
const CAPTION_BOTTOM = 134;
const CUE_BOTTOM = 130;
// Longest the call rings while Mira's greeting is written; then she uses the fixed one.
const OPENING_TIMEOUT_MS = 10000;
// One full ring (1 s tone + 4 s pause) before Mira picks up, even when her greeting is quick.
const MIN_RING_MS = 2500;
const RINGBACK = require('../assets/sounds/ringback.wav');

/** Video call with Mira in the language chosen on the home screen. */
export function TutorScreen({ token, language, onExit }: { token: string; language: PracticeLanguage; onExit: () => void }) {
  const openingMessage = language.opening;
  const insets = useSafeAreaInsets();
  const [stage, setStage] = useState({ width: 0, height: 0 });
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const recorderState = useAudioRecorderState(recorder, 200);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  // Mira "picks up" once her greeting is ready.
  const [ringing, setRinging] = useState(true);
  const ringTone = useAudioPlayer(RINGBACK);
  const [conversationId, setConversationId] = useState<number>();
  const [turnCount, setTurnCount] = useState(0);
  const [processing, setProcessing] = useState(false);
  // Which step of the turn is running, and how long each step took (phone-measured, server part).
  const [step, setStep] = useState<TurnStep>();
  const [timing, setTiming] = useState<TurnTiming>();
  const [finishing, setFinishing] = useState(false);
  // The review runs on the PC while Mira says goodbye.
  const [reviewing, setReviewing] = useState(false);
  const voice = useMiraVoice(language, token);
  const speaking = voice.speaking;
  // Waiting for Mira's audio to arrive looks like thinking, so her mouth only moves with real sound.
  const thinking = ringing || processing || voice.preparing;
  const [review, setReview] = useState<Review>();
  // Review that opens once Mira has finished saying goodbye.
  const [pendingReview, setPendingReview] = useState<Review>();
  const [error, setError] = useState('');
  const [subtitles, setSubtitles] = useState(false);
  const [models, setModels] = useState<ChatModels>();
  const [chosenModel, setChosenModel] = useState('');
  const [lastModel, setLastModel] = useState('');
  const [pickingModel, setPickingModel] = useState(false);

  useEffect(() => {
    SecureStore.getItemAsync(SUBTITLES_KEY).then((value) => setSubtitles(value === 'on')).catch(() => undefined);
    Promise.all([api<ChatModels>('/tutor/models/', {}, token), SecureStore.getItemAsync(MODEL_KEY).catch(() => null)])
      .then(([available, saved]) => {
        setModels(available);
        // A saved pick that is no longer installed falls back to the default.
        setChosenModel(available.models.some((model) => model.name === saved) ? saved! : available.default);
      })
      .catch(() => undefined);
  }, [token]);

  function pickModel(name: string) {
    setChosenModel(name);
    setPickingModel(false);
    SecureStore.setItemAsync(MODEL_KEY, name).catch(() => undefined);
  }

  // The label names the model that wrote Mira's last reply; before that, the one picked.
  const activeModel = lastModel || chosenModel;

  function toggleSubtitles() {
    const next = !subtitles;
    setSubtitles(next);
    SecureStore.setItemAsync(SUBTITLES_KEY, next ? 'on' : 'off').catch(() => undefined);
  }

  useEffect(() => {
    setAudioModeAsync({ playsInSilentMode: true, allowsRecording: true }).catch(() => undefined);
    // While the call "rings", the PC asks the model for a greeting with topic ideas. If that
    // fails or takes too long, Mira opens with the fixed greeting and the call starts on the
    // first message as before.
    // Like a real call: it rings at least once, and Mira picks up when her greeting is ready.
    ringTone.loop = true;
    ringTone.play();
    const startedRinging = Date.now();
    let answered = false;
    let left = false;
    let pickUpTimer: ReturnType<typeof setTimeout> | undefined;
    const pickUp = (opening: string, id?: number) => {
      if (answered || left) return;
      answered = true;
      pickUpTimer = setTimeout(() => {
        if (left) return;
        ringTone.pause();
        if (id) setConversationId(id);
        setMessages([{ role: 'assistant', content: opening }]);
        setRinging(false);
        voice.say(opening);
      }, Math.max(0, MIN_RING_MS - (Date.now() - startedRinging)));
    };
    const giveUp = setTimeout(() => pickUp(openingMessage), OPENING_TIMEOUT_MS);
    api<CallStart>('/tutor/calls/start/', { method: 'POST', body: JSON.stringify({ language: language.code }) }, token)
      .then((call) => pickUp(call.opening, call.conversation_id))
      .catch(() => pickUp(openingMessage))
      .finally(() => clearTimeout(giveUp));
    return () => {
      left = true;
      clearTimeout(giveUp);
      clearTimeout(pickUpTimer);
      ringTone.pause();
    };
    // Open the call once.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!pendingReview || voice.preparing || voice.speaking) return;
    const timer = setTimeout(() => setReview(pendingReview), 600);
    return () => clearTimeout(timer);
  }, [pendingReview, voice.preparing, voice.speaking]);

  async function startRecording() {
    if (ringing || processing || review || pendingReview) return;
    setError('');
    const permission = await AudioModule.requestRecordingPermissionsAsync();
    if (!permission.granted) {
      Alert.alert('Microphone permission', 'Allow microphone access to practise speaking.');
      return;
    }
    await voice.stop();
    await recorder.prepareToRecordAsync();
    recorder.record();
  }

  async function stopAndSend() {
    await recorder.stop();
    const uri = recorder.uri;
    if (!uri) {
      setError('The recording could not be saved. Please try again.');
      return;
    }
    setProcessing(true);
    setTiming({});
    try {
      setStep('text');
      const form = new FormData();
      form.append('audio', new File(uri));
      form.append('language', language.code);
      let started = Date.now();
      const heard = await apiForm<Transcript>('/tutor/transcribe/', form, token);
      setTiming({ text: Date.now() - started, textServer: heard.server_ms });

      setStep('mira');
      started = Date.now();
      const result = await api<VoiceReply>('/tutor/messages/', {
        method: 'POST',
        body: JSON.stringify({
          message: heard.transcript,
          language: language.code,
          ...(chosenModel ? { model: chosenModel } : {}),
          ...(conversationId ? { conversation_id: conversationId } : {}),
          defer_review: true,
        }),
      }, token);
      setTiming((current) => ({ ...current, mira: Date.now() - started, miraServer: result.server_ms }));
      const updated: ChatMessage[] = [...messages, { role: 'user', content: heard.transcript }];
      if (result.reply) updated.push({ role: 'assistant', content: result.reply });
      setConversationId(result.conversation_id);
      setTurnCount(result.turn_count);
      if (result.provider !== 'fallback') setLastModel(result.model);
      setMessages(updated);
      if (result.reply) voice.say(result.reply);
      if (result.completed && result.feedback) {
        const finished = { feedback: result.feedback, score: result.score, messages: updated };
        // Let Mira say goodbye before the review appears.
        if (result.reply) setPendingReview(finished);
        else setReview(finished);
      } else if (result.completed) {
        reviewWhileSayingGoodbye(result.conversation_id, updated);
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to process the recording.');
    } finally {
      setStep(undefined);
      setProcessing(false);
    }
  }

  /** Mira is saying goodbye: fetch the review now; it appears once she has finished speaking. */
  function reviewWhileSayingGoodbye(id: number, said: ChatMessage[]) {
    setReviewing(true);
    api<FinishedConversation>(`/tutor/conversations/${id}/finish/`, { method: 'POST' }, token)
      .then((result) => setPendingReview({ feedback: result.feedback, score: result.score, messages: result.turns }))
      .catch(() => setPendingReview({
        feedback: { summary: 'Call ended. The review could not be generated.', corrections: [] },
        score: null,
        messages: said,
      }))
      .finally(() => setReviewing(false));
  }

  async function endCall() {
    if (recorderState.isRecording) await recorder.stop();
    await voice.stop();
    // The call exists from the greeting on; with nothing said there is nothing to review.
    if (!conversationId || turnCount === 0) {
      onExit();
      return;
    }
    setFinishing(true);
    try {
      const result = await api<FinishedConversation>(`/tutor/conversations/${conversationId}/finish/`, { method: 'POST' }, token);
      setReview({ feedback: result.feedback, score: result.score, messages: result.turns });
    } catch {
      setReview({ feedback: { summary: 'Call ended. The review could not be generated.', corrections: [] }, score: null, messages });
    } finally {
      setFinishing(false);
    }
  }

  async function leaveCall() {
    if (recorderState.isRecording) await recorder.stop();
    await voice.stop();
    onExit();
  }

  /** Top-left ✕: leave without a review (asks first once something was said). */
  function confirmLeave() {
    if (!conversationId || turnCount === 0) {
      leaveCall();
      return;
    }
    Alert.alert('Leave the call?', 'You will go back home without a review. Use the red button to end the call and see your review.', [
      { text: 'Stay', style: 'cancel' },
      { text: 'Leave', style: 'destructive', onPress: leaveCall },
    ]);
  }

  const waitingForReview = finishing || ((reviewing || !!pendingReview) && !speaking && !voice.preparing);
  if (review) return <ReviewScreen review={review} onExit={onExit} />;
  if (ringing) return <CallingScreen language={language} onCancel={leaveCall} />;
  if (waitingForReview) return <PreparingReview />;

  const isRecording = recorderState.isRecording;
  const seconds = Math.max(1, Math.round(recorderState.durationMillis / 1000));
  const wrapping = finishing || reviewing || !!pendingReview;
  // Subtitles: Mira's latest line, and what speech recognition heard from the learner before it.
  const lastMiraIndex = messages.map((message) => message.role).lastIndexOf('assistant');
  const miraLine = lastMiraIndex >= 0 ? messages[lastMiraIndex]!.content : '';
  const youLine = lastMiraIndex > 0 && messages[lastMiraIndex - 1]!.role === 'user' ? messages[lastMiraIndex - 1]!.content : '';
  const avatarState: MiraState = isRecording ? 'listening' : thinking || waitingForReview ? 'thinking' : speaking ? 'speaking' : 'idle';

  return (
    <View style={styles.callPage}>
      <StatusBar style="light" />
      <View style={[styles.callTopBar, { paddingTop: insets.top + 10 }]}>
        <Pressable accessibilityLabel="Leave call without review" onPress={confirmLeave} disabled={finishing} style={styles.callCloseButton}>
          <CloseIcon />
        </Pressable>
        <View style={styles.callTopRight}>
          <Pressable
            accessibilityLabel={subtitles ? 'Hide subtitles' : 'Show subtitles'}
            accessibilityState={{ selected: subtitles }}
            onPress={toggleSubtitles}
            style={[styles.ccButton, subtitles && styles.ccButtonOn]}
          >
            <Text style={[styles.ccButtonText, subtitles && styles.ccButtonTextOn]}>CC</Text>
          </Pressable>
          <View style={styles.callScorePill}>
            <View style={styles.pillFlag}><Flag code={language.code} width={24} /></View>
            <BoltIcon />
            <Text accessibilityLabel={`${turnCount} replies so far`} style={styles.callScoreText}>{turnCount}</Text>
          </View>
        </View>
      </View>

      <View
        style={styles.callStage}
        onLayout={(event) => setStage({ width: event.nativeEvent.layout.width, height: event.nativeEvent.layout.height })}
      >
        {stage.height > 0 && <MiraAvatar state={avatarState} width={stage.width} height={stage.height} />}
        <View style={[styles.callCueSlot, { top: insets.top + 74 }]}>
          <CallCue state={avatarState} seconds={seconds} finishing={waitingForReview} />
        </View>
        {subtitles && !thinking && !isRecording && miraLine ? (
          <View
            style={[styles.captionBox, { maxHeight: Math.max(120, stage.height - CAPTION_BOTTOM - insets.top - CUE_BOTTOM) }]}
            accessibilityLiveRegion="polite"
          >
            {youLine ? <Text style={styles.captionYou} numberOfLines={2}>You: {youLine}</Text> : null}
            {/* A long reply scrolls inside the box instead of growing over the cue and Mira. */}
            <ScrollView style={styles.captionScroll} showsVerticalScrollIndicator>
              <Text style={styles.captionMira}>{miraLine}</Text>
            </ScrollView>
          </View>
        ) : null}
        <View style={styles.hangUpSlot}>
          <Pressable
            accessibilityLabel="End call and see review"
            onPress={endCall}
            disabled={processing || finishing || reviewing}
            style={({ pressed }) => [styles.hangUpButton, pressed && styles.hangUpButtonPressed, (processing || finishing || reviewing) && styles.buttonMuted]}
          >
            <HangUpIcon />
          </Pressable>
        </View>
      </View>

      <View style={[styles.callPanel, { paddingBottom: insets.bottom + 18 }]}>
        {activeModel ? (
          <Pressable
            accessibilityLabel={`Mira uses ${modelLabel(activeModel)}. Tap to change the model.`}
            disabled={isRecording || processing || wrapping}
            onPress={() => setPickingModel(true)}
            style={styles.modelChip}
          >
            <Text style={styles.modelChipText}>
              Model: {modelLabel(activeModel)}{chosenModel && chosenModel !== activeModel ? ` → ${modelLabel(chosenModel)} next` : ''}  ▾
            </Text>
          </Pressable>
        ) : null}
        <ModelPicker
          visible={pickingModel}
          models={models}
          current={chosenModel}
          onPick={pickModel}
          onClose={() => setPickingModel(false)}
        />
        <StepLights step={step} timing={timing} voicePreparing={voice.preparing} voiceMs={voice.startDelayMs} />
        {error ? <Text style={styles.callError}>{error}</Text> : null}
        {isRecording ? (
          <Pressable accessibilityLabel="Stop recording" onPress={stopAndSend} style={[styles.callButtonRing, styles.callButtonRingRecording]}>
            <View style={[styles.callButton, styles.callButtonRecording]}>
              <StopIcon />
              <Text style={styles.callButtonText}>RECORDING… TAP TO STOP</Text>
            </View>
          </Pressable>
        ) : (
          <Pressable
            accessibilityLabel="Start recording"
            disabled={thinking || speaking || wrapping}
            onPress={startRecording}
            style={[styles.callButtonRing, (thinking || speaking || wrapping) && styles.buttonMuted]}
          >
            <View style={styles.callButton}>
              {thinking || waitingForReview ? <ActivityIndicator color="#FFF" /> : <MicIcon />}
              <Text style={styles.callButtonText}>{ringing ? 'CALLING MIRA…' : waitingForReview ? 'PREPARING REVIEW' : thinking ? 'MIRA IS THINKING' : speaking ? 'MIRA IS SPEAKING' : 'TAP TO SPEAK'}</Text>
            </View>
          </Pressable>
        )}
      </View>
    </View>
  );
}

type TurnStep = 'text' | 'mira';
type TurnTiming = { text?: number; textServer?: number; mira?: number; miraServer?: number };

/**
 * Three tiny lights for the turn in progress: voice to text, AI answer, Mira's voice.
 * Grey = waiting, yellow = running, green = done. Fixed size, so nothing on screen moves;
 * the measured times are only in the accessibility label.
 */
function StepLights({ step, timing, voicePreparing, voiceMs }: {
  step?: TurnStep;
  timing?: TurnTiming;
  voicePreparing: boolean;
  voiceMs?: number;
}) {
  const t = timing ?? {};
  const lights = [
    { label: 'Voice', running: step === 'text', done: t.text !== undefined, ms: t.text },
    { label: 'AI', running: step === 'mira', done: t.mira !== undefined, ms: t.mira },
    { label: 'Reply', running: !step && voicePreparing, done: t.mira !== undefined && voiceMs !== undefined, ms: voiceMs },
  ];
  const described = lights.map((l) => `${l.label} ${l.running ? 'running' : l.ms !== undefined ? `${(l.ms / 1000).toFixed(1)} seconds` : 'waiting'}`).join(', ');
  return (
    <View accessibilityLabel={`Turn steps: ${described}`} style={{ height: 14, flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 14 }}>
      {lights.map(({ label, running, done }) => (
        <View key={label} style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
          <View style={{ width: 7, height: 7, borderRadius: 4, backgroundColor: running ? '#FFC93C' : done && timing ? '#58CC02' : 'rgba(255,255,255,0.18)' }} />
          <Text style={{ color: 'rgba(201,184,242,0.7)', fontSize: 10, fontWeight: '700', width: 32 }}>{label}</Text>
        </View>
      ))}
    </View>
  );
}

/** After the call: its own quiet screen while the review is written on the PC. */
function PreparingReview() {
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.callPage, { alignItems: 'center', justifyContent: 'center', gap: 18, paddingTop: insets.top, paddingBottom: insets.bottom }]}>
      <StatusBar style="light" />
      <ActivityIndicator color="#C9B8F2" size="large" />
      <Text style={{ color: '#FFF', fontSize: 24, fontWeight: '900' }}>Call ended</Text>
      <Text style={{ color: '#C9B8F2', fontSize: 16, textAlign: 'center', paddingHorizontal: 40, lineHeight: 22 }}>
        Mira is preparing your review.{'\n'}This takes about 15 seconds.
      </Text>
    </View>
  );
}

/** Before Mira picks up: her picture, "Calling…", a pulsing ring and a button to cancel. */
function CallingScreen({ language, onCancel }: { language: PracticeLanguage; onCancel: () => void }) {
  const insets = useSafeAreaInsets();
  const pulse = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    const loop = Animated.loop(Animated.timing(pulse, { toValue: 1, duration: 1600, useNativeDriver: true }));
    loop.start();
    return () => loop.stop();
  }, [pulse]);
  const ring = {
    opacity: pulse.interpolate({ inputRange: [0, 1], outputRange: [0.5, 0] }),
    transform: [{ scale: pulse.interpolate({ inputRange: [0, 1], outputRange: [1, 1.6] }) }],
  };
  return (
    <View style={[styles.callPage, { alignItems: 'center', paddingTop: insets.top + 90, paddingBottom: insets.bottom + 40 }]}>
      <StatusBar style="light" />
      <View style={{ width: 170, height: 170, alignItems: 'center', justifyContent: 'center' }}>
        <Animated.View style={[{ position: 'absolute', width: 170, height: 170, borderRadius: 85, borderWidth: 3, borderColor: '#C9B8F2' }, ring]} />
        <View style={{ width: 150, height: 150, borderRadius: 75, overflow: 'hidden', backgroundColor: '#3A2F7A' }}>
          <MiraAvatar state="idle" width={150} height={150} />
        </View>
      </View>
      <Text style={{ color: '#FFF', fontSize: 32, fontWeight: '900', marginTop: 28 }}>Mira</Text>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 8 }}>
        <Flag code={language.code} width={22} />
        <Text style={{ color: '#C9B8F2', fontSize: 17, fontWeight: '700' }}>Calling…</Text>
      </View>
      <View style={{ flex: 1 }} />
      <Pressable accessibilityLabel="Cancel the call" onPress={onCancel} style={({ pressed }) => [styles.hangUpButton, pressed && styles.hangUpButtonPressed]}>
        <HangUpIcon />
      </Pressable>
    </View>
  );
}

/** Wordless cue above Mira: sound waves while she talks, dots while she thinks, a timer while listening. */
function CallCue({ state, seconds, finishing }: { state: MiraState; seconds: number; finishing: boolean }) {
  const pulse = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 1, duration: 380, useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 0, duration: 380, useNativeDriver: true }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [pulse]);

  if (state === 'idle') {
    return <View style={styles.callCue}><Text style={styles.callCueText}>Your turn</Text></View>;
  }
  if (state === 'listening') {
    return <View style={[styles.callCue, styles.callCueListening]}><View style={styles.recDot} /><Text style={styles.callCueText}>Listening · {seconds}s</Text></View>;
  }
  if (state === 'thinking') {
    return (
      <View style={styles.callCue}>
        {[0, 1, 2].map((dot) => (
          <Animated.View key={dot} style={[styles.cueDot, { opacity: pulse.interpolate({ inputRange: [0, 1], outputRange: dot === 1 ? [1, 0.3] : [0.3, 1] }) }]} />
        ))}
        {finishing && <Text style={styles.callCueText}>  Preparing review</Text>}
      </View>
    );
  }
  return (
    <View style={styles.callCue}>
      {[0.5, 1, 0.7, 1, 0.5].map((base, bar) => (
        <Animated.View
          key={bar}
          style={[styles.cueBar, { transform: [{ scaleY: pulse.interpolate({ inputRange: [0, 1], outputRange: bar % 2 ? [base, 0.35] : [0.35, base] }) }] }]}
        />
      ))}
    </View>
  );
}

export function ReviewScreen({ review, onExit, backLabel = 'Home', eyebrow = 'CONVERSATION COMPLETE' }: {
  review: Review;
  onExit: () => void;
  backLabel?: string;
  eyebrow?: string;
}) {
  const insets = useSafeAreaInsets();
  const [showScore, setShowScore] = useState(false);
  const { feedback, messages, score } = review;
  if (showScore && score) return <ScoreScreen score={score} onBack={() => setShowScore(false)} onExit={onExit} exitLabel={`Back to ${backLabel.toLowerCase()}`} />;
  return (
    <View style={[styles.app, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      <View style={styles.reviewHeader}>
        <Pressable accessibilityLabel={`Back to ${backLabel}`} onPress={onExit} style={styles.reviewBack}>
          <Text style={styles.reviewBackText}>‹  {backLabel}</Text>
        </Pressable>
      </View>
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
        <Text style={styles.eyebrow}>{eyebrow}</Text>
        <Text style={styles.title}>Call review</Text>
        <CallReview feedback={feedback} messages={messages} />
        {score ? (
          <Pressable onPress={() => setShowScore(true)} style={({ pressed }) => [styles.button, pressed && styles.buttonMuted]}>
            <Text style={styles.buttonText}>Next: see my score  ›</Text>
          </Pressable>
        ) : (
          <Pressable onPress={onExit} style={({ pressed }) => [styles.button, pressed && styles.buttonMuted]}>
            <Text style={styles.buttonText}>Back to {backLabel.toLowerCase()}</Text>
          </Pressable>
        )}
      </ScrollView>
    </View>
  );
}
