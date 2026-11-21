import { Pressable, ScrollView, Text, View } from 'react-native';

import { styles } from './theme';
import { Lesson, User } from './types';

export function HomeScreen({ user, lessons, onOpen, onLogout }: {
  user: User;
  lessons: Lesson[];
  onOpen: (lesson: Lesson) => void;
  onLogout: () => void;
}) {
  return (
    <ScrollView contentContainerStyle={styles.page}>
      <View style={styles.headerRow}>
        <View>
          <Text style={styles.eyebrow}>TODAY'S PRACTICE</Text>
          <Text style={styles.title}>Hello, {user.name}</Text>
        </View>
        <Pressable onPress={onLogout}><Text style={styles.link}>Log out</Text></Pressable>
      </View>
      <View style={styles.hero}>
        <Text style={styles.heroIcon}>✦</Text>
        <Text style={styles.heroTitle}>Build confidence one answer at a time.</Text>
        <Text style={styles.heroText}>Complete the lesson, then continue the topic with your local AI tutor.</Text>
      </View>
      <Text style={styles.sectionTitle}>Lessons</Text>
      {lessons.map((lesson, index) => (
        <Pressable key={lesson.id} onPress={() => onOpen(lesson)} style={styles.lessonCard}>
          <View style={styles.lessonNumber}><Text style={styles.lessonNumberText}>{index + 1}</Text></View>
          <View style={styles.flex}>
            <Text style={styles.cardTitle}>{lesson.title}</Text>
            <Text style={styles.cardText}>{lesson.description}</Text>
            <Text style={styles.meta}>{lesson.exercise_count} exercises</Text>
          </View>
          <Text style={styles.chevron}>›</Text>
        </Pressable>
      ))}
    </ScrollView>
  );
}

