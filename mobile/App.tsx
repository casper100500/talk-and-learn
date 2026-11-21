import { StatusBar } from 'expo-status-bar';
import * as SecureStore from 'expo-secure-store';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { initialWindowMetrics, SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import { api } from './src/api';
import { styles } from './src/theme';
import { TutorScreen } from './src/TutorScreen';
import { Lesson, User } from './src/types';

type Session = { token: string; user: User };

export default function App() {
  const [token, setToken] = useState<string>();
  const [lesson, setLesson] = useState<Lesson>();
  const [error, setError] = useState('');

  useEffect(() => {
    async function openDevelopmentSession() {
      try {
        const storedToken = await SecureStore.getItemAsync('authToken');
        if (storedToken) {
          try {
            await api<User>('/auth/me/', {}, storedToken);
            setToken(storedToken);
            return;
          } catch {
            await SecureStore.deleteItemAsync('authToken');
          }
        }
        const session = await api<Session>('/auth/development-session/', { method: 'POST' });
        await SecureStore.setItemAsync('authToken', session.token);
        setToken(session.token);
      } catch (reason) {
        setError(reason instanceof Error ? reason.message : 'Unable to start the local session.');
      }
    }
    openDevelopmentSession();
  }, []);

  useEffect(() => {
    if (!token) return;
    api<Lesson[]>('/lessons/', {}, token)
      .then((lessons) => {
        if (!lessons.length) throw new Error('No published lesson is available.');
        setLesson(lessons[0]);
      })
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Unable to load voice practice.'));
  }, [token]);

  return (
    <SafeAreaProvider initialMetrics={initialWindowMetrics}>
      {token && lesson && !error ? (
        <TutorScreen lesson={lesson} token={token} />
      ) : (
        <SafeAreaView edges={['top', 'right', 'bottom', 'left']} style={styles.app}>
          <StatusBar style="dark" />
          {error ? (
            <View style={styles.centered}><Text style={styles.error}>{error}</Text></View>
          ) : (
            <ActivityIndicator style={styles.centered} />
          )}
        </SafeAreaView>
      )}
    </SafeAreaProvider>
  );
}
