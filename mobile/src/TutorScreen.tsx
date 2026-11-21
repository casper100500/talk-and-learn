import { AudioModule, RecordingPresets, setAudioModeAsync, useAudioRecorder, useAudioRecorderState } from 'expo-audio';
import * as Speech from 'expo-speech';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Pressable, ScrollView, Text, View } from 'react-native';

import { apiForm } from './api';
import { colors, styles } from './theme';
import { ChatMessage, ConversationFeedback, Lesson, VoiceReply } from './types';

const openingMessage = 'Hi, I am Mira. Tell me one thing you did yesterday.';

export function TutorScreen({ lesson, token, onBack }: { lesson: Lesson; token: string; onBack: () => void }) {
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const recorderState = useAudioRecorderState(recorder, 200);
  const [messages, setMessages] = useState<ChatMessage[]>([{ role: 'assistant', content: openingMessage }]);
  const [conversationId, setConversationId] = useState<number>();
  const [turnCount, setTurnCount] = useState(0);
  const [maxTurns, setMaxTurns] = useState(10);
  const [provider, setProvider] = useState('ready');
  const [processing, setProcessing] = useState(false);
  const [feedback, setFeedback] = useState<ConversationFeedback>();
  const [error, setError] = useState('');

  useEffect(() => {
    setAudioModeAsync({ playsInSilentMode: true, allowsRecording: true }).catch(() => undefined);
    Speech.speak(openingMessage, { language: 'en-US', rate: 0.92 });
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
      form.append('audio', { uri, name: 'answer.m4a', type: 'audio/mp4' } as unknown as Blob);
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
      Speech.speak(result.reply, { language: 'en-US', rate: 0.92 });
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

  if (feedback) {
    return (
      <ScrollView contentContainerStyle={styles.voiceReportPage}>
        <Pressable onPress={onBack}><Text style={styles.back}>‹ Back to lesson</Text></Pressable>
        <Text style={styles.eyebrow}>CONVERSATION COMPLETE</Text>
        <Text style={styles.title}>Your speaking report</Text>
        <View style={styles.reportSummary}><Text style={styles.reportSummaryText}>{feedback.summary}</Text></View>
        <Text style={styles.sectionTitle}>Transcript</Text>
        {messages.slice(1).map((message, index) => (
          <View key={index} style={styles.transcriptRow}>
            <Text style={styles.transcriptRole}>{message.role === 'user' ? 'YOU' : 'MIRA'}</Text>
            <Text style={styles.cardText}>{message.content}</Text>
          </View>
        ))}
        <Text style={styles.sectionTitle}>Useful corrections</Text>
        {feedback.corrections.length === 0 && <Text style={styles.cardText}>No detailed corrections are available yet.</Text>}
        {feedback.corrections.map((item, index) => (
          <View key={index} style={styles.correctionCard}>
            <Text style={styles.correctionOriginal}>{item.original}</Text>
            <Text style={styles.correctionBetter}>✓ {item.better}</Text>
            <Text style={styles.cardText}>{item.explanation}</Text>
          </View>
        ))}
      </ScrollView>
    );
  }

  return (
    <View style={styles.flex}>
      <View style={styles.voiceHeader}>
        <Pressable onPress={onBack}><Text style={styles.back}>‹ Back</Text></Pressable>
        <View style={styles.voiceProgressTrack}><View style={[styles.voiceProgressFill, { width: `${progress * 100}%` }]} /></View>
        <Text style={styles.voiceProgressLabel}>{turnCount}/{maxTurns}</Text>
      </View>
      <View style={styles.tutorStage}>
        <View style={[styles.tutorPortrait, recorderState.isRecording && styles.tutorPortraitListening]}>
          <Text style={styles.tutorPortraitText}>M</Text>
        </View>
        <Text style={styles.tutorName}>Mira</Text>
        <Text style={styles.meta}>{recorderState.isRecording ? `Listening · ${seconds}s` : processing ? provider : 'Your English tutor'}</Text>
      </View>
      <ScrollView contentContainerStyle={styles.voiceMessages}>
        {messages.map((message, index) => (
          <View key={index} style={[styles.bubble, message.role === 'user' ? styles.userBubble : styles.tutorBubble]}>
            <Text style={message.role === 'user' ? styles.userBubbleText : styles.cardText}>{message.content}</Text>
          </View>
        ))}
        {processing && <ActivityIndicator color={colors.purple} />}
      </ScrollView>
      {error ? <Text style={[styles.error, styles.voiceError]}>{error}</Text> : null}
      <View style={styles.voiceControls}>
        <Text style={styles.voiceHint}>{recorderState.isRecording ? 'Tap again when you finish speaking' : processing ? 'Whisper and Ollama are working…' : 'Tap the microphone and answer in English'}</Text>
        <Pressable
          accessibilityLabel={recorderState.isRecording ? 'Stop recording' : 'Start recording'}
          disabled={processing}
          onPress={recorderState.isRecording ? stopAndSend : startRecording}
          style={[styles.micButton, recorderState.isRecording && styles.micButtonRecording, processing && styles.buttonMuted]}
        >
          <Text style={styles.micButtonText}>{recorderState.isRecording ? '■' : '●'}</Text>
        </Pressable>
      </View>
    </View>
  );
}
