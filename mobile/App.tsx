import { StatusBar } from 'expo-status-bar';
import * as SecureStore from 'expo-secure-store';
import { useEffect, useState } from 'react';
import { ActivityIndicator, BackHandler, Text, View } from 'react-native';
import { initialWindowMetrics, SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import { api } from './src/api';
import { HomeScreen } from './src/HomeScreen';
import { LanguagePicker } from './src/LanguagePicker';
import { LANGUAGES, PracticeLanguage } from './src/languages';
import { PracticeScreen } from './src/PracticeScreen';
import { ProgressScreen } from './src/ProgressScreen';
import { styles } from './src/theme';
import { CallsScreen } from './src/CallsScreen';
import { TutorScreen } from './src/TutorScreen';
import { Screen, User } from './src/types';

type Session = { token: string; user: User };

const LANGUAGE_KEY = 'practiceLanguage';

export default function App() {
  const [token, setToken] = useState<string>();
  const [language, setLanguage] = useState<PracticeLanguage>();
  const [screen, setScreen] = useState<Screen>('home');
  const [error, setError] = useState('');

  useEffect(() => {
    async function openDevelopmentSession() {
      try {
        const savedLanguage = await SecureStore.getItemAsync(LANGUAGE_KEY);
        setLanguage(LANGUAGES.find((item) => item.code === savedLanguage));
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

  // Android back button returns to the menu instead of closing the app. The call screen
  // stays put so a stray press does not drop the call; it has its own leave button.
  useEffect(() => {
    const subscription = BackHandler.addEventListener('hardwareBackPress', () => {
      if (screen === 'home' || screen === 'call') return screen === 'call';
      setScreen('home');
      return true;
    });
    return () => subscription.remove();
  }, [screen]);

  function pickLanguage(next: PracticeLanguage) {
    setLanguage(next);
    setScreen('home');
    SecureStore.setItemAsync(LANGUAGE_KEY, next.code).catch(() => undefined);
  }

  const home = () => setScreen('home');

  function content() {
    if (!token) return null;
    if (!language || screen === 'language') {
      return <LanguagePicker current={language} onPick={pickLanguage} onBack={language ? home : undefined} />;
    }
    // After a call (and its review) the learner lands back in the call menu with the call listed.
    if (screen === 'call') return <TutorScreen token={token} language={language} onExit={() => setScreen('calls')} />;
    if (screen === 'calls') {
      return <CallsScreen token={token} language={language} onCall={() => setScreen('call')} onExit={home} />;
    }
    if (screen === 'practice') {
      return <PracticeScreen token={token} language={language} onExit={home} onCall={() => setScreen('call')} />;
    }
    if (screen === 'progress') return <ProgressScreen token={token} language={language} onExit={home} />;
    return <HomeScreen token={token} language={language} onOpen={setScreen} onChangeLanguage={() => setScreen('language')} />;
  }

  return (
    <SafeAreaProvider initialMetrics={initialWindowMetrics}>
      {token && !error ? (
        content()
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
