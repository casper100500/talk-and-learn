import { AudioModule, RecordingPresets, setAudioModeAsync, useAudioRecorder, useAudioRecorderState } from 'expo-audio';
import { File } from 'expo-file-system';
import * as Speech from 'expo-speech';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Pressable, ScrollView, Text, View } from 'react-native';

import { apiForm } from './api';
import { MiraAvatar, MiraState } from './MiraAvatar';
import { colors, styles } from './theme';
import { ChatMessage, ConversationFeedback, Lesson, VoiceReply } from './types';

const openingMessage = 'Hi, I am Mira. Tell me one thing you did yesterday.';

export function TutorScreen({ lesson, token }: { lesson: Lesson; token: string }) {
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const recorderState = useAudioRecorderState(recorder, 200);
  const [messages, setMessages] = useState<ChatMessage[]>([{ role: 'assistant', content: openingMessage }]);
  const [conversationId, setConversationId] = useState<number>();
  const [turnCount, setTurnCount] = useState(0);
  const [maxTurns, setMaxTurns] = useState(10);
  const [provider, setProvider] = useState('ready');
  const [processing, setProcessing] = useState(false);
  const [speaking, setSpeaking] = useState(true);
  const [feedback, setFeedback] = useState<ConversationFeedback>();
  const [error, setError] = useState('');

  useEffect(() => {
    setAudioModeAsync({ playsInSilentMode: true, allowsRecording: true }).catch(() => undefined);
    Speech.speak(openingMessage, {
      language: 'en-US', rate: 0.92,
      onStart: () => setSpeaking(true),
      onDone: () => setSpeaking(false),
      onStopped: () => setSpeaking(false),
      onError: () => setSpeaking(false),
    });
    return () => { Speech.stop(); };
  }, []);

  async function startRecording() {
    if (processing || feedback) return;
    setError('');
    const permission = await AudioModule.requestRecordingPermissionsAsync();
    if (!permission.granted) {
      Alert.alert('Microphone permission', 'Allow microphone access to practise speaking.');
      return;
    }
    await Speech.stop();
    setSpeaking(false);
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
    setProvider('transcribing');
    try {
      const form = new FormData();
      form.append('audio', new File(uri));
      form.append('lesson_id', String(lesson.id));
      if (conversationId) form.append('conversation_id', String(conversationId));
      const result = await apiForm<VoiceReply>('/tutor/voice/', form, token);
      setConversationId(result.conversation_id);
      setTurnCount(result.turn_count);
      setMaxTurns(result.max_turns);
      setProvider(result.provider);
      setMessages((current) => [
        ...current,
        { role: 'user', content: result.transcript },
        { role: 'assistant', content: result.reply },
      ]);
      Speech.speak(result.reply, {
        language: 'en-US', rate: 0.92,
        onStart: () => setSpeaking(true),
        onDone: () => setSpeaking(false),
        onStopped: () => setSpeaking(false),
        onError: () => setSpeaking(false),
      });
      if (result.completed && result.feedback) setFeedback(result.feedback);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to process the recording.');
      setProvider('try again');
    } finally {
      setProcessing(false);
    }
  }

  const progress = Math.min(turnCount / maxTurns, 1);
  const seconds = Math.max(1, Math.round(recorderState.durationMillis / 1000));
  const avatarState: MiraState = recorderState.isRecording ? 'listening' : processing ? 'thinking' : speaking ? 'speaking' : 'idle';
  const latestMessage = messages[messages.length - 1];

  if (feedback) {
    return (
      <ScrollView contentContainerStyle={styles.voiceReportPage}>
        <Text style={styles.eyebrow}>CONVERSATION COMPLETE</Text>
        <Text style={styles.title}>Review your conversation</Text>
        <Text style={styles.reportLabel}>KEY TAKEAWAY</Text>
        <View style={styles.reportSummary}><Text style={styles.reportSummaryText}>{feedback.summary}</Text></View>
        <Text style={styles.sectionTitle}>Quick corrections</Text>
        {feedback.corrections.length === 0 && <Text style={styles.cardText}>No detailed corrections are available yet.</Text>}
        {feedback.corrections.map((item, index) => (
          <View key={index} style={styles.correctionCard}>
            <Text style={styles.correctionCaption}>YOU SAID</Text>
            <Text style={styles.correctionOriginal}>{item.original}</Text>
            <Text style={styles.correctionCaption}>BETTER TO SAY</Text>
            <Text style={styles.correctionBetter}>{item.better}</Text>
            <Text style={styles.cardText}>{item.explanation}</Text>
          </View>
        ))}
        <Text style={styles.sectionTitle}>Full conversation</Text>
        {messages.slice(1).map((message, index) => (
          <View key={index} style={styles.transcriptRow}>
            <Text style={styles.transcriptRole}>{message.role === 'user' ? 'YOU' : 'MIRA'}</Text>
            <Text style={styles.cardText}>{message.content}</Text>
          </View>
        ))}
      </ScrollView>
    );
  }

  return (
    <View style={styles.voiceCallPage}>
      <View style={styles.voiceHeader}>
        <View style={styles.voiceProgressTrack}><View style={[styles.voiceProgressFill, { width: `${progress * 100}%` }]} /></View>
        <Text style={styles.voiceProgressLabel}>{turnCount}/{maxTurns}</Text>
      </View>
      <View style={styles.tutorStage}>
        <View style={styles.callBubble}>
          <Text style={styles.callBubbleText}>{latestMessage.content}</Text>
        </View>
        <MiraAvatar state={avatarState} />
        <View style={styles.callStatusPill}>
          <Text style={styles.callStatusText}>{recorderState.isRecording ? `LISTENING · ${seconds}s` : processing ? provider.toUpperCase() : speaking ? 'MIRA IS SPEAKING' : 'YOUR TURN'}</Text>
        </View>
      </View>
      {error ? <Text style={[styles.error, styles.voiceError]}>{error}</Text> : null}
      <View style={styles.voiceControls}>
        <Pressable
          accessibilityLabel={recorderState.isRecording ? 'Stop recording' : 'Start recording'}
          disabled={processing || speaking}
          onPress={recorderState.isRecording ? stopAndSend : startRecording}
          style={[styles.speakButton, recorderState.isRecording && styles.speakButtonRecording, (processing || speaking) && styles.buttonMuted]}
        >
          {processing ? <ActivityIndicator color="#FFF" /> : <Text style={styles.speakButtonText}>{recorderState.isRecording ? '■  TAP TO STOP' : speaking ? '♫  MIRA IS SPEAKING' : '●  TAP TO SPEAK'}</Text>}
        </Pressable>
        <Text style={styles.voiceHint}>{recorderState.isRecording ? 'Finish your sentence, then stop' : processing ? 'Turning your speech into a reply…' : speaking ? 'Listen to Mira' : 'Answer in English when you are ready'}</Text>
      </View>
    </View>
  );
}
