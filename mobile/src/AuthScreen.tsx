import * as SecureStore from 'expo-secure-store';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, View } from 'react-native';
import { Text, TextInput } from './AppText';

import { api } from './api';
import { Button } from './Button';
import { styles } from './theme';
import { User } from './types';

export function AuthScreen({ onAuthenticated }: { onAuthenticated: (token: string, user: User) => void }) {
  const [registering, setRegistering] = useState(true);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit() {
    setLoading(true);
    setError('');
    try {
      const result = await api<{ token: string; user: User }>(
        registering ? '/auth/register/' : '/auth/login/',
        {
          method: 'POST',
          body: JSON.stringify({ email, password, ...(registering ? { name } : {}) }),
        },
      );
      await SecureStore.setItemAsync('authToken', result.token);
      onAuthenticated(result.token, result.user);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to connect to the backend.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <KeyboardAvoidingView style={styles.centered} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={styles.authCard}>
        <Text style={styles.eyebrow}>TALK AND LEARN</Text>
        <Text style={styles.title}>{registering ? 'Create your account' : 'Welcome back'}</Text>
        <Text style={styles.subtitle}>A small first step toward your personal AI language tutor.</Text>
        {registering && <TextInput style={styles.input} value={name} onChangeText={setName} placeholder="Your name" />}
        <TextInput
          style={styles.input}
          value={email}
          onChangeText={setEmail}
          placeholder="Email"
          keyboardType="email-address"
          autoCapitalize="none"
        />
        <TextInput style={styles.input} value={password} onChangeText={setPassword} placeholder="Password" secureTextEntry />
        {!!error && <Text style={styles.error}>{error}</Text>}
        <Button label={loading ? 'Please wait…' : registering ? 'Create account' : 'Log in'} onPress={submit} disabled={loading} />
        <Pressable onPress={() => { setRegistering(!registering); setError(''); }}>
          <Text style={styles.link}>{registering ? 'Already have an account? Log in' : 'New here? Create an account'}</Text>
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

