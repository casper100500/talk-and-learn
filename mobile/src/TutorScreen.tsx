import { AudioModule, RecordingPresets, setAudioModeAsync, useAudioPlayer, useAudioRecorder, useAudioRecorderState } from 'expo-audio';
import { File } from 'expo-file-system';
import * as SecureStore from 'expo-secure-store';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Animated, Pressable, ScrollView, Switch, View } from 'react-native';
import { Text } from './AppText';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api, apiForm, apiStream } from './api';
import { CloseIcon, HangUpIcon } from './Icons';
import { MiraAvatar, MiraState } from './MiraAvatar';
import { useMiraVoice } from './miraVoice';
import { getVoicePause, PAUSE_MS } from './voicePause';
import { CallReview } from './CallReview';
import { MicButton } from './MicButton';
import { Strings, strings } from './i18n';
import { colors, styles } from './theme';
import { Flag } from './Flag';
import { PracticeLanguage } from './languages';
import { modelLabel } from './ModelPicker';
import { QuickCorrections } from './QuickCorrections';
import { ChatMessage, ChatModels, ConversationFeedback, ConversationScore, CallStart, FinishedConversation, Transcript, VoiceReply, Correction } from './types';

export type Review = { feedback: ConversationFeedback; score: ConversationScore | null; messages: ChatMessage[] };

const SUBTITLES_KEY = 'callSubtitles';
export const MODEL_KEY = 'chatModel';
export const DETAILS_KEY = 'callDetails';
// Longest the call rings while Mira's greeting is written; then she uses the fixed one.
const OPENING_TIMEOUT_MS = 10000;
const CALL_GOAL = 6;
const CALL_GOAL_STEP = 3;
const HANDS_FREE_KEY = 'handsFree';
// Hands-free voice detection (loudness in dB from the recorder's metering).
const HANDS_FREE_GAP_MS = 400; // after Mira stops, before the microphone opens (no echo)
const SPEECH_ABOVE_FLOOR_DB = 14; // louder than the room's noise by this much = speech
const SPEECH_MIN_DB = -45;
const RING_AFTER_MS = 400; // the countdown shows after this much silence, not between two words
const THINKING_MAX_MS = 30000; // "Still thinking" holds the turn open this long at most
const TAP_NOISE_MS = 500; // the sound of tapping the button is not speech
const MAX_TURN_MS = 60000; // without the time spent thinking
const MAX_WAIT_MS = 25000; // nothing said for this long: listen again from scratch
// Loudness readings (dB) drive the waves around the microphone while recording.
const RECORDING = { ...RecordingPresets.HIGH_QUALITY, isMeteringEnabled: true };

/** Voice loudness 0..1 from a dB reading (about -50 dB is silence, 0 dB the loudest). */
function micLevel(db?: number): number {
  return db === undefined ? 0.3 : Math.max(0, Math.min(1, (db + 50) / 45));
}
// The ring lasts at least this long before Mira's greeting is turned into speech (which
// then adds a second or two while it keeps ringing).
const MIN_RING_MS = 1800;
const RINGBACK = require('../assets/sounds/ringtone.wav');

/** Video call with Mira in the language chosen on the home screen. */
export function TutorScreen({ token, language, onExit }: { token: string; language: PracticeLanguage; onExit: () => void }) {
  const openingMessage = language.opening;
  const t = strings(language.code);
  const insets = useSafeAreaInsets();
  const [stage, setStage] = useState({ width: 0, height: 0 });
  const recorder = useAudioRecorder(RECORDING);
  const recorderState = useAudioRecorderState(recorder, 100);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  // Mira "picks up" once her greeting is ready.
  const [ringing, setRinging] = useState(true);
  const [answering, setAnswering] = useState(false);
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
  // Times of the turn in progress; they are sent to the server's log at Mira's first sound.
  // They are complete when the whole reply has arrived and Mira's first sound was heard.
  const turnLog = useRef<TurnLog>(undefined);
  const firstSound = useRef<{ at: number; voiceMs: number }>(undefined);
  function reportTurn() {
    const log = turnLog.current;
    const sound = firstSound.current;
    if (!log || !sound) return;
    turnLog.current = undefined;
    const { conversationId: id, stoppedAt, ...times } = log;
    api(`/tutor/conversations/${id}/timings/`, {
      method: 'POST',
      body: JSON.stringify({ ...times, total_ms: Math.max(0, sound.at - stoppedAt), voice_ms: sound.voiceMs, streamed: true }),
    }, token).catch(() => undefined);
  }
  useEffect(() => {
    firstSound.current = voice.startDelayMs === undefined ? undefined : { at: Date.now(), voiceMs: voice.startDelayMs };
    reportTurn();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [voice.startDelayMs]);
  /** What the grammar checker found, shown while the AI writes the review. */
  const [quick, setQuick] = useState<Correction[]>([]);
  const [error, setError] = useState('');
  const [subtitles, setSubtitles] = useState(false);
  // Model name and step timings: only when the learner turned them on in Settings.
  const [showDetails, setShowDetails] = useState(false);
  // Hands-free: the phone listens by itself after Mira speaks and sends when the learner pauses.
  const [handsFree, setHandsFree] = useState(false);
  // thinkingSince: when the learner tapped "Still thinking", 0 = not thinking; thought: such time in all.
  const speech = useRef({ started: 0, heard: false, lastLoud: 0, floor: -60, sending: false, thinkingSince: 0, thought: 0 });
  // What the microphone shows during a pause: the part of it that is left, or that it is on hold.
  const [timeLeft, setTimeLeft] = useState<number>();
  const [stillThinking, setStillThinking] = useState(false);
  const handsFreeOn = useRef(false);
  const [models, setModels] = useState<ChatModels>();
  const [chosenModel, setChosenModel] = useState('');
  const [lastModel, setLastModel] = useState('');

  useEffect(() => {
    SecureStore.getItemAsync(SUBTITLES_KEY).then((value) => setSubtitles(value === 'on')).catch(() => undefined);
    SecureStore.getItemAsync(DETAILS_KEY).then((value) => setShowDetails(value === 'on')).catch(() => undefined);
    SecureStore.getItemAsync(HANDS_FREE_KEY).then((value) => { handsFreeOn.current = value === 'on'; setHandsFree(value === 'on'); }).catch(() => undefined);
    Promise.all([api<ChatModels>('/tutor/models/', {}, token), SecureStore.getItemAsync(MODEL_KEY).catch(() => null)])
      .then(([available, saved]) => {
        setModels(available);
        // A saved pick that is no longer installed falls back to the default.
        setChosenModel(available.models.some((model) => model.name === saved) ? saved! : available.default);
      })
      .catch(() => undefined);
  }, [token]);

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
    // Like a real call: it keeps ringing while her greeting is written and turned into speech;
    // Mira "picks up" at the moment her voice starts (see the effect below), so the call never
    // opens on a thinking Mira.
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
        if (id) setConversationId(id);
        setMessages([{ role: 'assistant', content: opening }]);
        setAnswering(true);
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

  // Pick up once the greeting is audible (or its voice failed: then show the call anyway).
  useEffect(() => {
    if (!ringing || !answering || voice.preparing) return;
    ringTone.pause();
    setRinging(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ringing, answering, voice.preparing, voice.speaking]);

  useEffect(() => {
    if (!pendingReview || voice.preparing || voice.speaking) return;
    const timer = setTimeout(() => setReview(pendingReview), 600);
    return () => clearTimeout(timer);
  }, [pendingReview, voice.preparing, voice.speaking]);

  function switchHandsFree(on: boolean) {
    handsFreeOn.current = on;
    setHandsFree(on);
    SecureStore.setItemAsync(HANDS_FREE_KEY, on ? 'on' : 'off').catch(() => undefined);
    // Switching to Tap: the microphone goes off and waits for a tap; what hands-free was
    // recording is dropped, not sent.
    if (!on && recorderState.isRecording) {
      speech.current.sending = true;
      recorder.stop().catch(() => undefined).finally(() => { speech.current.sending = false; });
    }
  }

  // Hands-free, step 1: once Mira has finished speaking and nothing else is going on, listen.
  const canListen = handsFree && !ringing && !processing && !voice.preparing && !voice.speaking
    && !recorderState.isRecording && !finishing && !reviewing && !pendingReview && !review;
  useEffect(() => {
    if (!canListen) return;
    const timer = setTimeout(() => { startRecording(true); }, HANDS_FREE_GAP_MS);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [canListen]);

  // Hands-free, step 2: follow the loudness while recording. Speech = clearly above the room's
  // noise floor; after speech, a pause (chosen in Settings) sends the turn, unless the learner
  // asked for time to think. Only silence for a long time: drop it and listen again.
  useEffect(() => {
    const db = recorderState.metering;
    if (!handsFree || !recorderState.isRecording || db === undefined || speech.current.sending) return;
    const now = Date.now();
    const state = speech.current;
    if (!state.started) Object.assign(state, { started: now, heard: false, lastLoud: now, floor: db, thinkingSince: 0, thought: 0 });
    state.floor = db < state.floor ? db : state.floor + 0.02; // the quietest level, slowly rising
    if (db > Math.max(state.floor + SPEECH_ABOVE_FLOOR_DB, SPEECH_MIN_DB)) {
      if (!state.thinkingSince || now - state.thinkingSince > TAP_NOISE_MS) {
        state.heard = true;
        state.lastLoud = now;
        stopThinking();
      }
    }
    if (state.thinkingSince && now - state.thinkingSince > THINKING_MAX_MS) stopThinking();
    const pauseMs = PAUSE_MS[getVoicePause()];
    const quietMs = now - state.lastLoud;
    const counting = state.heard && !state.thinkingSince;
    setTimeLeft(counting && quietMs > RING_AFTER_MS ? Math.max(0, 1 - (quietMs - RING_AFTER_MS) / (pauseMs - RING_AFTER_MS)) : undefined);
    const send = counting && (quietMs > pauseMs || now - state.started - state.thought > MAX_TURN_MS);
    const restart = !state.heard && now - state.started > MAX_WAIT_MS;
    if (send) {
      state.sending = true;
      stopAndSend().finally(() => { state.sending = false; });
    } else if (restart) {
      state.sending = true;
      recorder.stop().catch(() => undefined).finally(() => { state.sending = false; state.started = 0; });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [recorderState.metering, recorderState.durationMillis, recorderState.isRecording, handsFree]);

  /** The learner speaks again, taps again, or the time is up: the pause counts from now. */
  function stopThinking() {
    const state = speech.current;
    if (!state.thinkingSince) return;
    state.thought += Date.now() - state.thinkingSince;
    state.thinkingSince = 0;
    state.lastLoud = Date.now();
    setStillThinking(false);
  }

  /** "Still thinking": the answer is not sent until the learner has spoken again. */
  function toggleThinking() {
    const state = speech.current;
    if (state.sending) return;
    if (state.thinkingSince) {
      stopThinking();
      return;
    }
    state.thinkingSince = Date.now();
    setStillThinking(true);
    setTimeLeft(undefined);
  }

  /** Tap on the microphone: send now, without waiting for the pause. */
  function sendNow() {
    if (speech.current.sending) return;
    speech.current.sending = true;
    stopAndSend().finally(() => { speech.current.sending = false; });
  }

  /** auto: opened by hands-free; it gives up if the learner switched to Tap in the meantime. */
  async function startRecording(auto = false) {
    if (ringing || processing || review || pendingReview) return;
    setError('');
    const permission = await AudioModule.requestRecordingPermissionsAsync();
    if (!permission.granted) {
      handsFreeOn.current = false;
      setHandsFree(false);
      Alert.alert(t.micTitle, t.micText);
      return;
    }
    await voice.stop();
    speech.current = { started: 0, heard: false, lastLoud: 0, floor: -60, sending: false, thinkingSince: 0, thought: 0 };
    setTimeLeft(undefined);
    setStillThinking(false);
    await recorder.prepareToRecordAsync();
    if (auto && !handsFreeOn.current) return;
    recorder.record();
  }

  async function stopAndSend() {
    await recorder.stop();
    const stoppedAt = Date.now();
    const uri = recorder.uri;
    if (!uri) {
      setError(t.recordingFailed);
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
      const textMs = Date.now() - started;
      setTiming({ text: textMs, textServer: heard.server_ms });

      setStep('mira');
      started = Date.now();
      const said: ChatMessage[] = [...messages, { role: 'user', content: heard.transcript }];
      const spoken: string[] = [];
      let firstSentenceMs: number | undefined;
      let result: VoiceReply | undefined;
      // Mira speaks each sentence as soon as it is written, while the AI writes the rest.
      await apiStream<ReplyEvent>('/tutor/messages/', {
        message: heard.transcript,
        language: language.code,
        ...(chosenModel ? { model: chosenModel } : {}),
        ...(conversationId ? { conversation_id: conversationId } : {}),
        stream: true,
      }, token, (event) => {
        if (event.type === 'done') {
          result = event;
          return;
        }
        if (firstSentenceMs === undefined) {
          firstSentenceMs = Date.now() - started;
          setTiming((current) => ({ ...current, mira: firstSentenceMs }));
          setStep(undefined);
          setProcessing(false);
          firstSound.current = undefined; // the time of the last turn's sound is not this turn's
          voice.begin();
        }
        spoken.push(event.text);
        voice.add(event.text);
        setMessages([...said, { role: 'assistant', content: spoken.join(' ') }]);
      });
      if (!result) throw new Error('Unable to process the recording.');
      turnLog.current = {
        conversationId: result.conversation_id,
        stoppedAt,
        upload_ms: Math.max(0, textMs - heard.server_ms),
        whisper_ms: heard.server_ms,
        first_sentence_ms: firstSentenceMs ?? Date.now() - started,
        reply_ms: Date.now() - started,
      };
      reportTurn();
      const updated: ChatMessage[] = [...said];
      if (result.reply) updated.push({ role: 'assistant', content: result.reply });
      setConversationId(result.conversation_id);
      setTurnCount(result.turn_count);
      if (result.provider !== 'fallback') setLastModel(result.model);
      setMessages(updated);
      if (result.completed && result.feedback) {
        const finished = { feedback: result.feedback, score: result.score, messages: updated };
        // Let Mira say goodbye before the review appears.
        if (result.reply) setPendingReview(finished);
        else setReview(finished);
      } else if (result.completed) {
        reviewWhileSayingGoodbye(result.conversation_id, updated);
      }
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : 'Unable to process the recording.';
      // Silence or noise: hands-free simply listens again; tap mode says so briefly.
      if (message === 'No speech heard.') setError(handsFree ? '' : t.noSpeech);
      else setError(message);
    } finally {
      voice.end(); // also after an error, so the call does not wait for more sentences
      setStep(undefined);
      setProcessing(false);
    }
  }

  /** First corrections within about a second; without them the waiting screen is just simpler. */
  function fetchQuickCorrections(id: number) {
    api<{ corrections: Correction[] }>(`/tutor/conversations/${id}/quick-corrections/`, {}, token)
      .then((result) => setQuick(result.corrections))
      .catch(() => undefined);
  }

  /** Mira is saying goodbye: fetch the review now; it appears once she has finished speaking. */
  function reviewWhileSayingGoodbye(id: number, said: ChatMessage[]) {
    setReviewing(true);
    fetchQuickCorrections(id);
    api<FinishedConversation>(`/tutor/conversations/${id}/finish/`, { method: 'POST' }, token)
      .then((result) => setPendingReview({ feedback: result.feedback, score: result.score, messages: result.turns }))
      .catch(() => setPendingReview({
        feedback: { summary: t.reviewFailed, corrections: [] },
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
    fetchQuickCorrections(conversationId);
    try {
      const result = await api<FinishedConversation>(`/tutor/conversations/${conversationId}/finish/`, { method: 'POST' }, token);
      setReview({ feedback: result.feedback, score: result.score, messages: result.turns });
    } catch {
      setReview({ feedback: { summary: t.reviewFailed, corrections: [] }, score: null, messages });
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
    Alert.alert(t.leaveTitle, t.leaveText, [
      { text: t.stay, style: 'cancel' },
      { text: t.leave, style: 'destructive', onPress: leaveCall },
    ]);
  }

  const waitingForReview = finishing || ((reviewing || !!pendingReview) && !speaking && !voice.preparing);
  if (review) return <ReviewScreen review={review} onExit={onExit} language={language} token={token} backLabel={t.calls} />;
  if (ringing) return <CallingScreen language={language} onCancel={leaveCall} />;
  if (waitingForReview) return <PreparingReview t={t} quick={quick} />;

  const isRecording = recorderState.isRecording;
  const wrapping = finishing || reviewing || !!pendingReview;
  // Subtitles: Mira's latest line, and what speech recognition heard from the learner before it.
  const lastMiraIndex = messages.map((message) => message.role).lastIndexOf('assistant');
  const miraLine = lastMiraIndex >= 0 ? messages[lastMiraIndex]!.content : '';
  const youLine = lastMiraIndex > 0 && messages[lastMiraIndex - 1]!.role === 'user' ? messages[lastMiraIndex - 1]!.content : '';
  const avatarState: MiraState = isRecording ? 'listening' : thinking || waitingForReview ? 'thinking' : speaking ? 'speaking' : 'idle';

  return (
    <View style={styles.callPage}>
      <StatusBar style="light" />
      {/* Top: close, progress, CC; under the progress bar the three step lights. */}
      <View style={{ position: 'absolute', zIndex: 10, top: 0, left: 0, right: 0, paddingTop: insets.top + 10, gap: 8 }}>
      <View style={[styles.callTopBar, { position: 'relative' }]}>
        <Pressable accessibilityLabel="Leave call without review" onPress={confirmLeave} disabled={finishing} style={styles.callCloseButton}>
          <CloseIcon />
        </Pressable>
        <CallProgress done={turnCount} />
        <Pressable
          accessibilityLabel={subtitles ? 'Hide subtitles' : 'Show subtitles'}
          accessibilityState={{ selected: subtitles }}
          onPress={toggleSubtitles}
          style={[styles.ccButton, subtitles && styles.ccButtonOn]}
        >
          <Text style={[styles.ccButtonText, subtitles && styles.ccButtonTextOn]}>CC</Text>
        </Pressable>
      </View>
      <View style={{ alignSelf: 'center', paddingHorizontal: 12, paddingVertical: 4, borderRadius: 10, backgroundColor: 'rgba(10,8,24,0.45)' }}>
        <StepLights labels={t.lights} step={step} timing={timing} voicePreparing={voice.preparing} voiceMs={voice.startDelayMs} />
      </View>
      </View>

      <View
        style={styles.callStage}
        onLayout={(event) => setStage({ width: event.nativeEvent.layout.width, height: event.nativeEvent.layout.height })}
      >
        {stage.height > 0 && <MiraAvatar state={avatarState} width={stage.width} height={stage.height} />}
        {/* Stays while the learner answers (hands-free records right after Mira speaks). */}
        {subtitles && !thinking && miraLine ? (
          <View
            style={[styles.captionBox, { bottom: 42, backgroundColor: 'rgba(10,8,24,0.42)', padding: 10, maxHeight: Math.max(90, stage.height * 0.28) }]}
            accessibilityLiveRegion="polite"
          >
            {youLine ? <Text style={[styles.captionYou, { fontSize: 12 }]} numberOfLines={1}>{t.you}: {youLine}</Text> : null}
            {/* A long reply scrolls inside the box instead of growing over the cue and Mira. */}
            <ScrollView style={styles.captionScroll} showsVerticalScrollIndicator>
              <Text style={[styles.captionMira, { fontSize: 15, lineHeight: 20, fontWeight: '600' }]}>{miraLine}</Text>
            </ScrollView>
          </View>
        ) : null}
      </View>

      <View style={[styles.callPanel, { paddingTop: 12, gap: 6, paddingBottom: insets.bottom + 8 }]}>
        {showDetails && activeModel ? (
          <Text style={{ color: '#8E89B3', fontSize: 11, textAlign: 'center' }} numberOfLines={1}>{modelLabel(activeModel)}</Text>
        ) : null}
        {error ? <Text style={[styles.callError, { fontSize: 12, padding: 6 }]} numberOfLines={2}>{error}</Text> : null}
        {/* Real-time talk: more time before the answer is sent. The row keeps its height, so nothing moves. */}
        {handsFree ? (
          <View style={{ height: 40, alignItems: 'center', justifyContent: 'center' }}>
            {isRecording ? (
              <Pressable
                accessibilityRole="button"
                accessibilityState={{ selected: stillThinking }}
                onPress={toggleThinking}
                hitSlop={8}
                style={({ pressed }) => ({ paddingHorizontal: 18, paddingVertical: 8, borderRadius: 20, backgroundColor: stillThinking ? '#58CC02' : pressed ? '#4B4670' : '#3B3858' })}
              >
                <Text style={{ color: stillThinking ? '#10240A' : '#FFF', fontSize: 14, fontWeight: '800' }}>{stillThinking ? t.takeYourTime : t.stillThinking}</Text>
              </Pressable>
            ) : null}
          </View>
        ) : null}
        {/* Hang up on the left of the microphone, like a phone call; the mode switch on the right. */}
        <View style={{ flexDirection: 'row', alignItems: 'center' }}>
          <View style={{ flex: 1, alignItems: 'center' }}>
            <Pressable
              accessibilityLabel="End call and see review"
              // During Mira's spoken goodbye review, hanging up just stops her: the written review
              // appears as soon as it is ready.
              onPress={reviewing || pendingReview ? () => { voice.stop(); } : endCall}
              disabled={processing || finishing}
              style={({ pressed }) => [styles.hangUpButton, { width: 52, height: 52, borderRadius: 26, borderWidth: 2 }, pressed && styles.hangUpButtonPressed, (processing || finishing) && styles.buttonMuted]}
            >
              <HangUpIcon />
            </Pressable>
          </View>
          <MicButton
            mode={isRecording ? 'recording' : thinking || speaking || wrapping || ringing ? 'waiting' : 'idle'}
            level={micLevel(recorderState.metering)}
            label={isRecording ? (handsFree ? t.listeningHandsFree : t.tapToSend) : handsFree && !thinking && !speaking && !wrapping && !ringing ? t.handsFreeReady : ringing ? t.callingButton : waitingForReview ? t.preparingReviewButton : thinking ? t.miraThinking : speaking ? t.miraSpeaking : t.tapToSpeak}
            timeLeft={handsFree ? timeLeft : undefined}
            thinking={handsFree && stillThinking}
            onPress={isRecording ? sendNow : () => { startRecording(); }}
          />
          {/* Real-time talk (hands-free) on or off: a plain switch with a short label. */}
          <View style={{ flex: 1, alignItems: 'center', gap: 2 }}>
            <Switch
              accessibilityLabel={t.realTime}
              value={handsFree}
              onValueChange={switchHandsFree}
              trackColor={{ false: '#3B3858', true: '#7C5CFF' }}
              thumbColor="#FFF"
            />
            <Text style={{ color: '#B9B4D6', fontSize: 11, fontWeight: '700' }} numberOfLines={1}>{t.realTime}</Text>
          </View>
        </View>
      </View>
    </View>
  );
}

type TurnStep = 'text' | 'mira';
/** One line of a streamed reply: a sentence of Mira, or the result at the end. */
type ReplyEvent = { type: 'sentence'; text: string } | ({ type: 'done' } & VoiceReply);
type TurnLog = { conversationId: number; stoppedAt: number; upload_ms: number; whisper_ms: number; first_sentence_ms: number; reply_ms: number };
type TurnTiming = { text?: number; textServer?: number; mira?: number; miraServer?: number };

/**
 * Three tiny lights for the turn in progress: voice to text, AI answer, Mira's voice.
 * Grey = waiting, yellow = running, green = done. Fixed size, so nothing on screen moves;
 * the measured times are only in the accessibility label.
 */
function StepLights({ labels, step, timing, voicePreparing, voiceMs }: {
  labels: string[];
  step?: TurnStep;
  timing?: TurnTiming;
  voicePreparing: boolean;
  voiceMs?: number;
}) {
  const t = timing ?? {};
  const lights = [
    { label: labels[0]!, running: step === 'text', done: t.text !== undefined, ms: t.text },
    { label: labels[1]!, running: step === 'mira', done: t.mira !== undefined, ms: t.mira },
    { label: labels[2]!, running: !step && voicePreparing, done: t.mira !== undefined && voiceMs !== undefined, ms: voiceMs },
  ];
  const described = lights.map((l) => `${l.label} ${l.running ? 'running' : l.ms !== undefined ? `${(l.ms / 1000).toFixed(1)} seconds` : 'waiting'}`).join(', ');
  return (
    <View accessibilityLabel={`Turn steps: ${described}`} style={{ height: 14, flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 14 }}>
      {lights.map(({ label, running, done }) => (
        <View key={label} style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
          <View style={{ width: 7, height: 7, borderRadius: 4, backgroundColor: running ? '#FFC93C' : done && timing ? '#58CC02' : 'rgba(255,255,255,0.18)' }} />
          <Text style={{ color: 'rgba(230,222,255,0.9)', fontSize: 10, fontWeight: '700', width: 44 }}>{label}</Text>
        </View>
      ))}
    </View>
  );
}

/** Duolingo-style call progress: 6 replies to start with, 3 more each time the call goes on. */
function CallProgress({ done }: { done: number }) {
  const goal = done <= CALL_GOAL ? CALL_GOAL : CALL_GOAL + Math.ceil((done - CALL_GOAL) / CALL_GOAL_STEP) * CALL_GOAL_STEP;
  return (
    <View accessibilityLabel={`${done} of ${goal}`} style={{ flex: 1, flexDirection: 'row', alignItems: 'center', gap: 8, marginHorizontal: 12 }}>
      <View style={{ flex: 1, height: 12, borderRadius: 6, backgroundColor: 'rgba(255,255,255,0.22)', overflow: 'hidden' }}>
        <View style={{ width: `${Math.min(100, (done / goal) * 100)}%`, height: '100%', borderRadius: 6, backgroundColor: '#58CC02' }} />
      </View>
      <Text style={{ color: '#FFF', fontSize: 12, fontWeight: '800', textShadowColor: 'rgba(0,0,0,0.5)', textShadowRadius: 3 }}>{done}/{goal}</Text>
    </View>
  );
}

/** After the call: its own quiet screen while the review is written on the PC. */
function PreparingReview({ t, quick }: { t: Strings; quick: Correction[] }) {
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.callPage, { alignItems: 'center', justifyContent: 'center', gap: 18, paddingTop: insets.top + 24, paddingBottom: insets.bottom + 24 }]}>
      <StatusBar style="light" />
      <ActivityIndicator color="#C9B8F2" size="large" />
      <Text style={{ color: '#FFF', fontSize: 24, fontWeight: '900' }}>{t.callEnded}</Text>
      <Text style={{ color: '#C9B8F2', fontSize: 16, textAlign: 'center', paddingHorizontal: 40, lineHeight: 22 }}>{t.preparingReview}</Text>
      {quick.length > 0 ? <QuickCorrections corrections={quick} t={t} /> : null}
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
        <Text style={{ color: '#C9B8F2', fontSize: 17, fontWeight: '700' }}>{strings(language.code).calling}</Text>
      </View>
      <View style={{ flex: 1 }} />
      <Pressable accessibilityLabel={strings(language.code).cancelCall} onPress={onCancel} style={({ pressed }) => [styles.hangUpButton, pressed && styles.hangUpButtonPressed]}>
        <HangUpIcon />
      </Pressable>
    </View>
  );
}

/** The review read aloud by Mira: each mistake as "you said … / better … / rule", in order. */
function spokenReview(feedback: ConversationFeedback, t: Strings): string {
  const lines = feedback.corrections.flatMap((c) => (c.mistakes?.length
    ? c.mistakes.map((m) => t.spokenMistake(m.wrong, m.right, m.why))
    : [t.spokenMistake(c.original, c.better, c.explanation)]));
  if (!lines.length) return t.spokenNone;
  let text = t.spokenIntro(lines.length);
  for (const line of lines) {
    if ((text + line).length > 2800) break; // the voice service reads at most 3000 characters
    text += ` ${line}`;
  }
  return text;
}

export function ReviewScreen({ review, onExit, language, token, backLabel, eyebrow }: {
  review: Review;
  token: string;
  onExit: () => void;
  language: PracticeLanguage;
  backLabel?: string;
  eyebrow?: string;
}) {
  const insets = useSafeAreaInsets();
  const t = strings(language.code);
  const { feedback, messages, score } = review;
  const back = backLabel ?? t.home;
  const voice = useMiraVoice(language, token);
  const listening = voice.preparing || voice.speaking;
  useEffect(() => () => { voice.stop(); }, [voice.stop]);
  return (
    <View style={[styles.app, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      <View style={styles.reviewHeader}>
        <Pressable accessibilityLabel={`${t.back}: ${back}`} onPress={onExit} style={styles.reviewBack}>
          <Text style={styles.reviewBackText}>‹  {back}</Text>
        </Pressable>
      </View>
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
        <Text style={styles.eyebrow}>{eyebrow ?? t.callComplete}</Text>
        <Text style={styles.title}>{t.reviewTitle}</Text>
        {score ? <CompactScore score={score} t={t} /> : null}
        <Pressable
          onPress={() => (listening ? voice.stop() : voice.say(spokenReview(feedback, t)))}
          style={({ pressed }) => [styles.button, { backgroundColor: listening ? '#3B3858' : colors.purple }, pressed && styles.buttonMuted]}
        >
          {voice.preparing ? <ActivityIndicator color="#FFF" /> : <Text style={styles.buttonText}>{listening ? t.stopListening : t.listen}</Text>}
        </Pressable>
        <CallReview feedback={feedback} messages={messages} t={t} />
      </ScrollView>
    </View>
  );
}

/** The call's score in two lines: the total with its label, then the three parts. */
function CompactScore({ score, t }: { score: ConversationScore; t: Strings }) {
  const parts: [string, number | null][] = [[t.accuracy, score.accuracy], [t.fluency, score.fluency], [t.vocabulary, score.vocabulary]];
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 14, paddingVertical: 6 }}>
      <Text style={{ color: colors.purple, fontSize: 34, fontWeight: '900' }}>{score.overall}</Text>
      <View style={styles.flex}>
        <Text style={{ color: colors.ink, fontSize: 15, fontWeight: '800' }}>{t.scoreLabels[score.label] ?? score.label}</Text>
        <Text style={{ color: colors.muted, fontSize: 13 }}>
          {parts.map(([label, value]) => `${label} ${value ?? '–'}`).join(' · ')}
        </Text>
      </View>
    </View>
  );
}
