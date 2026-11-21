import { AudioModule, RecordingPresets, setAudioModeAsync, useAudioRecorder, useAudioRecorderState } from 'expo-audio';
import { File } from 'expo-file-system';
import { StatusBar } from 'expo-status-bar';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Animated, Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { api, apiForm } from './api';
import { BoltIcon, CloseIcon, HangUpIcon, MicIcon, StopIcon } from './Icons';
import { MiraAvatar, MiraState } from './MiraAvatar';
import { useMiraVoice } from './miraVoice';
import { diffWords } from './textDiff';
import { styles } from './theme';
import { Flag } from './Flag';
import { LANGUAGES, PracticeLanguage } from './languages';
import { ScoreScreen } from './ScoreScreen';
import { ChatMessage, ConversationFeedback, ConversationScore, FinishedConversation, Lesson, VoiceReply } from './types';

type Review = { feedback: ConversationFeedback; score: ConversationScore | null; messages: ChatMessage[] };

export function TutorScreen({ lesson, token }: { lesson: Lesson; token: string }) {
  const [language, setLanguage] = useState<PracticeLanguage>();
  if (!language) return <LanguagePicker onPick={setLanguage} />;
  return <VoiceCall lesson={lesson} token={token} language={language} onExit={() => setLanguage(undefined)} />;
}

function LanguagePicker({ onPick }: { onPick: (language: PracticeLanguage) => void }) {
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.pickerPage, { paddingTop: insets.top + 28, paddingBottom: insets.bottom + 24 }]}>
      <StatusBar style="light" />
      <Text style={styles.pickerEyebrow}>CALL MIRA</Text>
      <Text style={styles.pickerTitle}>Which language do you want to practise?</Text>
      <View style={styles.pickerList}>
        {LANGUAGES.map((language) => (
          <Pressable
            key={language.code}
            accessibilityLabel={`Practise ${language.name}`}
            onPress={() => onPick(language)}
            style={({ pressed }) => [styles.languageCard, pressed && styles.languageCardPressed]}
          >
            <View style={styles.flagFrame}><Flag code={language.code} width={72} /></View>
            <View style={styles.flex}>
              <Text style={styles.languageName}>{language.name}</Text>
              <Text style={styles.languageNative}>{language.nativeName}</Text>
            </View>
            <Text style={styles.languageChevron}>›</Text>
          </Pressable>
        ))}
      </View>
    </View>
  );
}

function VoiceCall({ lesson, token, language, onExit }: { lesson: Lesson; token: string; language: PracticeLanguage; onExit: () => void }) {
  const openingMessage = language.opening;
  const insets = useSafeAreaInsets();
  const [stage, setStage] = useState({ width: 0, height: 0 });
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const recorderState = useAudioRecorderState(recorder, 200);
  const [messages, setMessages] = useState<ChatMessage[]>([{ role: 'assistant', content: openingMessage }]);
  const [conversationId, setConversationId] = useState<number>();
  const [turnCount, setTurnCount] = useState(0);
  const [maxTurns, setMaxTurns] = useState(5);
  const [processing, setProcessing] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const voice = useMiraVoice(language, token);
  const speaking = voice.speaking;
  const [review, setReview] = useState<Review>();
  const [error, setError] = useState('');

  useEffect(() => {
    setAudioModeAsync({ playsInSilentMode: true, allowsRecording: true }).catch(() => undefined);
    voice.say(openingMessage);
    // Say the greeting once when the call opens.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function startRecording() {
    if (processing || review) return;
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
    try {
      const form = new FormData();
      form.append('audio', new File(uri));
      form.append('lesson_id', String(lesson.id));
      form.append('language', language.code);
      if (conversationId) form.append('conversation_id', String(conversationId));
      const result = await apiForm<VoiceReply>('/tutor/voice/', form, token);
      const updated: ChatMessage[] = [...messages, { role: 'user', content: result.transcript }];
      if (result.reply) updated.push({ role: 'assistant', content: result.reply });
      setConversationId(result.conversation_id);
      setTurnCount(result.turn_count);
      setMaxTurns(result.max_turns);
      setMessages(updated);
      if (result.reply) voice.say(result.reply);
      if (result.completed && result.feedback) setReview({ feedback: result.feedback, score: result.score, messages: updated });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to process the recording.');
    } finally {
      setProcessing(false);
    }
  }

  async function endCall() {
    if (recorderState.isRecording) await recorder.stop();
    await voice.stop();
    if (!conversationId) {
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
    if (!conversationId) {
      leaveCall();
      return;
    }
    Alert.alert('Leave the call?', 'You will go back to the language choice without a review. Use the red button to end the call and see your review.', [
      { text: 'Stay', style: 'cancel' },
      { text: 'Leave', style: 'destructive', onPress: leaveCall },
    ]);
  }

  if (review) return <ReviewScreen review={review} onExit={onExit} />;

  const isRecording = recorderState.isRecording;
  const seconds = Math.max(1, Math.round(recorderState.durationMillis / 1000));
  const avatarState: MiraState = isRecording ? 'listening' : processing || finishing ? 'thinking' : speaking ? 'speaking' : 'idle';

  return (
    <View style={styles.callPage}>
      <StatusBar style="light" />
      <View style={[styles.callTopBar, { paddingTop: insets.top + 10 }]}>
        <Pressable accessibilityLabel="Leave call without review" onPress={confirmLeave} disabled={finishing} style={styles.callCloseButton}>
          <CloseIcon />
        </Pressable>
        <View style={styles.callScorePill}>
          <View style={styles.pillFlag}><Flag code={language.code} width={24} /></View>
          <BoltIcon />
          <Text style={styles.callScoreText}>{turnCount} / {maxTurns}</Text>
        </View>
      </View>

      <View
        style={styles.callStage}
        onLayout={(event) => setStage({ width: event.nativeEvent.layout.width, height: event.nativeEvent.layout.height })}
      >
        {stage.height > 0 && <MiraAvatar state={avatarState} width={stage.width} height={stage.height} />}
        <View style={[styles.callCueSlot, { top: insets.top + 74 }]}>
          <CallCue state={avatarState} seconds={seconds} finishing={finishing} />
        </View>
        <View style={styles.hangUpSlot}>
          <Pressable
            accessibilityLabel="End call and see review"
            onPress={endCall}
            disabled={processing || finishing}
            style={({ pressed }) => [styles.hangUpButton, pressed && styles.hangUpButtonPressed, (processing || finishing) && styles.buttonMuted]}
          >
            <HangUpIcon />
          </Pressable>
        </View>
      </View>

      <View style={[styles.callPanel, { paddingBottom: insets.bottom + 18 }]}>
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
            disabled={processing || speaking || finishing}
            onPress={startRecording}
            style={[styles.callButtonRing, (processing || speaking || finishing) && styles.buttonMuted]}
          >
            <View style={styles.callButton}>
              {processing || finishing ? <ActivityIndicator color="#FFF" /> : <MicIcon />}
              <Text style={styles.callButtonText}>{finishing ? 'PREPARING REVIEW' : processing ? 'MIRA IS THINKING' : speaking ? 'MIRA IS SPEAKING' : 'TAP TO SPEAK'}</Text>
            </View>
          </Pressable>
        )}
      </View>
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

function ReviewScreen({ review, onExit }: { review: Review; onExit: () => void }) {
  const insets = useSafeAreaInsets();
  const [showScore, setShowScore] = useState(false);
  const { feedback, messages, score } = review;
  if (showScore && score) return <ScoreScreen score={score} onBack={() => setShowScore(false)} onExit={onExit} />;
  return (
    <View style={[styles.app, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      <View style={styles.reviewHeader}>
        <Pressable accessibilityLabel="Back to language choice" onPress={onExit} style={styles.reviewBack}>
          <Text style={styles.reviewBackText}>‹  Languages</Text>
        </Pressable>
      </View>
      <ScrollView contentContainerStyle={[styles.voiceReportPage, { paddingBottom: insets.bottom + 28 }]}>
        <Text style={styles.eyebrow}>CONVERSATION COMPLETE</Text>
        <Text style={styles.title}>Review your conversation</Text>
        <Text style={styles.reportLabel}>KEY TAKEAWAY</Text>
        <View style={styles.reportSummary}><Text style={styles.reportSummaryText}>{feedback.summary}</Text></View>
        <Text style={styles.sectionTitle}>Quick corrections</Text>
        {feedback.corrections.length === 0 && <Text style={styles.cardText}>No detailed corrections are available yet.</Text>}
        {feedback.corrections.map((item, index) => {
          const diff = diffWords(String(item.original ?? ''), String(item.better ?? ''));
          return (
          <View key={index} style={styles.correctionCard}>
            <Text style={styles.correctionCaption}>YOU SAID</Text>
            <Text style={styles.correctionOriginal}>
              {diff.original.map((token, i) => (
                <Text key={i} style={token.changed ? styles.mistakeWord : undefined}>{token.text}</Text>
              ))}
            </Text>
            <Text style={styles.correctionCaption}>BETTER TO SAY</Text>
            <Text style={styles.correctionBetter}>
              {diff.better.map((token, i) => (
                <Text key={i} style={token.changed ? styles.fixedWord : undefined}>{token.text}</Text>
              ))}
            </Text>
            <Text style={styles.cardText}>{item.explanation}</Text>
          </View>
          );
        })}
        <Text style={styles.sectionTitle}>Full conversation</Text>
        {messages.map((message, index) => (
          <View key={index} style={styles.transcriptRow}>
            <Text style={styles.transcriptRole}>{message.role === 'user' ? 'YOU' : 'MIRA'}</Text>
            <Text style={styles.cardText}>{message.content}</Text>
          </View>
        ))}
        {score ? (
          <Pressable onPress={() => setShowScore(true)} style={({ pressed }) => [styles.button, pressed && styles.buttonMuted]}>
            <Text style={styles.buttonText}>Next: see my score  ›</Text>
          </Pressable>
        ) : (
          <Pressable onPress={onExit} style={({ pressed }) => [styles.button, pressed && styles.buttonMuted]}>
            <Text style={styles.buttonText}>Start a new conversation</Text>
          </Pressable>
        )}
      </ScrollView>
    </View>
  );
}
