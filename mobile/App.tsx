import { StatusBar } from 'expo-status-bar';
import * as SecureStore from 'expo-secure-store';
import { useEffect, useState } from 'react';
import { ActivityIndicator } from 'react-native';
import { initialWindowMetrics, SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import { api } from './src/api';
import { AuthScreen } from './src/AuthScreen';
import { HomeScreen } from './src/HomeScreen';
import { LessonScreen } from './src/LessonScreen';
import { styles } from './src/theme';
import { TutorScreen } from './src/TutorScreen';
import { Lesson, Screen, User } from './src/types';

export default function App() {
  const [token, setToken] = useState<string>();
  const [user, setUser] = useState<User>();
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [lesson, setLesson] = useState<Lesson>();
  const [screen, setScreen] = useState<Screen>('home');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    SecureStore.getItemAsync('authToken')
      .then(async (storedToken) => {
        if (!storedToken) return;
        try {
          const currentUser = await api<User>('/auth/me/', {}, storedToken);
          setToken(storedToken);
          setUser(currentUser);
        } catch {
          await SecureStore.deleteItemAsync('authToken');
        }
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!token) return;
    api<Lesson[]>('/lessons/', {}, token).then(setLessons).catch(() => setLessons([]));
  }, [token]);

  async function logout() {
    if (token) {
      await api('/auth/logout/', { method: 'POST' }, token).catch(() => undefined);
    }
    await SecureStore.deleteItemAsync('authToken');
    setToken(undefined);
    setUser(undefined);
    setScreen('home');
  }

  let content;
  if (loading) {
    content = <ActivityIndicator style={styles.centered} />;
  } else if (!token || !user) {
    content = <AuthScreen onAuthenticated={(nextToken, nextUser) => { setToken(nextToken); setUser(nextUser); }} />;
  } else if (screen === 'lesson' && lesson) {
    content = <LessonScreen lesson={lesson} token={token} onBack={() => setScreen('home')} onTutor={() => setScreen('tutor')} />;
  } else if (screen === 'tutor' && lesson) {
    content = <TutorScreen lesson={lesson} token={token} onBack={() => setScreen('lesson')} />;
  } else {
    content = <HomeScreen user={user} lessons={lessons} onOpen={(nextLesson) => { setLesson(nextLesson); setScreen('lesson'); }} onLogout={logout} />;
  }

  return (
    <SafeAreaProvider initialMetrics={initialWindowMetrics}>
      <SafeAreaView edges={['top', 'right', 'bottom', 'left']} style={styles.app}>
        <StatusBar style="dark" />
        {content}
      </SafeAreaView>
    </SafeAreaProvider>
  );
}
