import { useState } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, ScrollView, Text, TextInput, View } from 'react-native';

import { api } from './api';
import { colors, styles } from './theme';
import { ChatMessage, Lesson } from './types';

export function TutorScreen({ lesson, token, onBack }: { lesson: Lesson; token: string; onBack: () => void }) {
  const [messages, setMessages] = useState<ChatMessage[]>([
    { role: 'assistant', content: 'Tell me one thing you did yesterday. I will help with the English.' },
  ]);
  const [conversationId, setConversationId] = useState<number>();
  const [provider, setProvider] = useState('local tutor');
  const [text, setText] = useState('');
  const [loading, setLoading] = useState(false);

  async function send() {
    const message = text.trim();
    if (!message || loading) return;
    setText('');
    setMessages((current) => [...current, { role: 'user', content: message }]);
    setLoading(true);
    try {
      const result = await api<{ conversation_id: number; reply: string; provider: string }>(
        '/tutor/messages/',
        {
          method: 'POST',
          body: JSON.stringify({ message, conversation_id: conversationId, lesson_id: lesson.id }),
        },
        token,
      );
      setConversationId(result.conversation_id);
      setProvider(result.provider);
      setMessages((current) => [...current, { role: 'assistant', content: result.reply }]);
    } catch (reason) {
      setMessages((current) => [...current, { role: 'assistant', content: reason instanceof Error ? reason.message : 'Unable to reply.' }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={styles.chatHeader}>
        <Pressable onPress={onBack}><Text style={styles.back}>‹ Back</Text></Pressable>
        <View style={styles.avatar}><Text style={styles.avatarText}>AI</Text></View>
        <View style={styles.flex}>
          <Text style={styles.cardTitle}>Mira, your tutor</Text>
          <Text style={styles.meta}>{loading ? 'Thinking…' : provider}</Text>
        </View>
      </View>
      <ScrollView contentContainerStyle={styles.messages}>
        {messages.map((message, index) => (
          <View key={index} style={[styles.bubble, message.role === 'user' ? styles.userBubble : styles.tutorBubble]}>
            <Text style={message.role === 'user' ? styles.userBubbleText : styles.cardText}>{message.content}</Text>
          </View>
        ))}
        {loading && <ActivityIndicator color={colors.purple} />}
      </ScrollView>
      <View style={styles.composer}>
        <TextInput style={[styles.input, styles.composerInput]} value={text} onChangeText={setText} placeholder="Write in English…" multiline />
        <Pressable onPress={send} style={styles.send}><Text style={styles.sendText}>↑</Text></Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

