import { Modal, Pressable, ScrollView, View } from 'react-native';
import { Text } from './AppText';

import { styles } from './theme';
import { ChatModels } from './types';

/** "qwen3-vl:4b-instruct-q4_K_M" -> "qwen3-vl 4b" */
export function modelLabel(name: string): string {
  const [base, tag = ''] = name.split(':');
  const size = tag.split('-')[0];
  return size && size !== 'latest' ? `${base} ${size}` : base ?? name;
}

/** Bottom sheet listing the local models that can be Mira's chat model. */
export function ModelPicker({ visible, models, current, onPick, onClose }: {
  visible: boolean;
  models?: ChatModels;
  current: string;
  onPick: (name: string) => void;
  onClose: () => void;
}) {
  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <Pressable accessibilityLabel="Close model list" style={styles.sheetBackdrop} onPress={onClose} />
      <View style={styles.sheet}>
        <Text style={styles.sheetTitle}>Mira's model</Text>
        <Text style={styles.cardText}>
          Local models that fit your GPU. The change applies from Mira's next reply.
        </Text>
        <ScrollView style={styles.sheetList}>
          {(models?.models ?? []).map((model) => {
            const selected = model.name === current;
            return (
              <Pressable
                key={model.name}
                accessibilityLabel={`Use ${modelLabel(model.name)}`}
                accessibilityState={{ selected }}
                onPress={() => onPick(model.name)}
                style={[styles.sheetRow, selected && styles.optionSelected]}
              >
                <View style={styles.flex}>
                  <Text style={styles.cardTitle}>{modelLabel(model.name)}</Text>
                  <Text style={styles.cardText}>
                    {[model.parameters, model.size_gb ? `${model.size_gb} GB` : '', model.default ? 'default' : ''].filter(Boolean).join(' · ')}
                  </Text>
                </View>
                {selected && <Text style={styles.languageChevron}>✓</Text>}
              </Pressable>
            );
          })}
        </ScrollView>
        {models?.review_model ? (
          <Text style={styles.meta}>Review after the call: {modelLabel(models.review_model)}</Text>
        ) : null}
      </View>
    </Modal>
  );
}
