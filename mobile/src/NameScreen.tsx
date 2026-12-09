import { StatusBar } from 'expo-status-bar';
import { useState } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, View } from 'react-native';
import { Text, TextInput } from './AppText';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { colors, styles } from './theme';

/** First launch on a phone: the only question is the learner's name. */
export function NameScreen({ onSave }: { onSave: (name: string) => Promise<void> }) {
  const insets = useSafeAreaInsets();
  const [name, setName] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  async function save() {
    if (!name.trim() || saving) return;
    setSaving(true);
    setError('');
    try {
      await onSave(name.trim());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to reach the PC.');
      setSaving(false);
    }
  }

  return (
    <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={[styles.app, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      <View style={[styles.centered, { alignItems: 'stretch', gap: 14 }]}>
        <Text style={styles.eyebrow}>TALK AND LEARN</Text>
        <Text style={styles.title}>Hi! What's your name?</Text>
        <Text style={{ color: colors.muted, fontSize: 15 }}>Mira will call you by it. No account or password needed.</Text>
        <TextInput
          value={name}
          onChangeText={setName}
          placeholder="Your name"
          autoFocus
          autoCapitalize="words"
          maxLength={40}
          returnKeyType="done"
          onSubmitEditing={save}
          style={{ backgroundColor: '#FFF', borderWidth: 1, borderColor: colors.border, borderRadius: 12, padding: 14, fontSize: 18, color: colors.ink }}
        />
        {error ? <Text style={styles.error}>{error}</Text> : null}
        <Pressable
          onPress={save}
          disabled={!name.trim() || saving}
          style={({ pressed }) => [styles.button, (pressed || !name.trim()) && styles.buttonMuted]}
        >
          {saving ? <ActivityIndicator color="#FFF" /> : <Text style={styles.buttonText}>Continue</Text>}
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}
