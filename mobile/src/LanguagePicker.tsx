import { StatusBar } from 'expo-status-bar';
import { Pressable, View } from 'react-native';
import { Text } from './AppText';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Flag } from './Flag';
import { LANGUAGES, PracticeLanguage } from './languages';
import { styles } from './theme';

export function LanguagePicker({ current, onPick, onBack }: {
  current?: PracticeLanguage;
  onPick: (language: PracticeLanguage) => void;
  onBack?: () => void;
}) {
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.pickerPage, { paddingTop: insets.top + 18, paddingBottom: insets.bottom + 24 }]}>
      <StatusBar style="light" />
      {onBack && (
        <Pressable accessibilityLabel="Back" onPress={onBack} style={styles.darkBack}>
          <Text style={styles.darkBackText}>‹  Back</Text>
        </Pressable>
      )}
      <Text style={styles.pickerEyebrow}>TALK AND LEARN</Text>
      <Text style={styles.pickerTitle}>Which language do you want to practise?</Text>
      <View style={styles.pickerList}>
        {LANGUAGES.map((language) => (
          <Pressable
            key={language.code}
            accessibilityLabel={`Practise ${language.name}`}
            onPress={() => onPick(language)}
            style={({ pressed }) => [
              styles.languageCard,
              current?.code === language.code && styles.languageCardSelected,
              pressed && styles.languageCardPressed,
            ]}
          >
            <View style={styles.flagFrame}><Flag code={language.code} width={72} /></View>
            <View style={styles.flex}>
              <Text style={styles.languageName}>{language.name}</Text>
              <Text style={styles.languageNative}>{language.nativeName}</Text>
            </View>
            <Text style={styles.languageChevron}>{current?.code === language.code ? '✓' : '›'}</Text>
          </Pressable>
        ))}
      </View>
    </View>
  );
}
