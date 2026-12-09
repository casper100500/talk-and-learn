import { Pressable } from 'react-native';
import { Text } from './AppText';
import { styles } from './theme';

export function Button({ label, onPress, disabled = false }: {
  label: string;
  onPress: () => void;
  disabled?: boolean;
}) {
  return (
    <Pressable disabled={disabled} onPress={onPress} style={({ pressed }) => [styles.button, (pressed || disabled) && styles.buttonMuted]}>
      <Text style={styles.buttonText}>{label}</Text>
    </Pressable>
  );
}
