import { StyleSheet, View } from 'react-native';

import { Text } from './AppText';
import type { Strings } from './i18n';
import { colors } from './theme';
import type { Spending } from './types';

/** What the paid OpenAI requests cost so far, and how much of the limit is left. */
export function SpendingCard({ spending, t }: { spending: Spending; t: Strings }) {
  const { state, limit, left } = spending;
  const alert = state === 'near' || state === 'reached';
  const share = limit ? Math.min(spending.spent / limit, 1) : 0;
  const rows: [string, number | null][] = [
    [t.spendToday, spending.today],
    [t.spendChat, spending.chat],
    [t.spendReview, spending.review],
    [t.spendOther, spending.other],
    [t.spendPerCall, spending.per_call],
  ];
  return (
    <View style={c.card}>
      <Text style={c.title}>{t.spendTitle}</Text>
      <Text style={c.total}>
        {t.money(spending.spent, 4)}
        {limit !== null ? <Text style={c.limit}> {t.spendOf(t.money(limit, 2))}</Text> : null}
      </Text>
      {limit !== null && left !== null ? (
        <>
          <View
            accessibilityRole="progressbar"
            accessibilityValue={{ min: 0, max: 100, now: Math.round(share * 100) }}
            style={c.track}
          >
            <View style={[c.fill, alert && c.fillAlert, { width: `${share * 100}%` }]} />
          </View>
          <Text style={c.note}>{t.spendLeft(t.money(left, 4), spending.calls_left)}</Text>
        </>
      ) : null}
      {state !== 'ok' ? <Text style={c.warning}>{t.spendWarnings[state]}</Text> : null}
      <View style={c.rows}>
        {rows.map(([name, value]) => value === null ? null : (
          <View key={name} style={c.row}>
            <Text style={c.rowName}>{name}</Text>
            <Text style={c.rowValue}>{t.money(value, 4)}</Text>
          </View>
        ))}
      </View>
      <Text style={c.note}>
        {spending.since ? t.spendSince(new Date(spending.since).toLocaleDateString(t.locale, { day: 'numeric', month: 'long' })) : t.spendNothing}
      </Text>
    </View>
  );
}

const c = StyleSheet.create({
  card: { backgroundColor: '#FFF', borderWidth: 1, borderColor: colors.border, borderRadius: 10, padding: 12, gap: 6 },
  title: { color: colors.ink, fontSize: 15, fontWeight: '800' },
  total: { color: colors.ink, fontSize: 24, fontWeight: '800' },
  limit: { color: colors.muted, fontSize: 15, fontWeight: '400' },
  track: { height: 10, borderRadius: 5, backgroundColor: colors.purpleSoft, overflow: 'hidden' },
  fill: { height: '100%', backgroundColor: colors.purple },
  fillAlert: { backgroundColor: colors.coral },
  note: { color: colors.muted, fontSize: 13, lineHeight: 18 },
  warning: { color: '#A33232', backgroundColor: '#FCECEC', fontSize: 14, fontWeight: '700', padding: 10, borderRadius: 10 },
  rows: { marginTop: 4 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 38, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: colors.border },
  rowName: { color: colors.muted, fontSize: 14, flex: 1 },
  rowValue: { color: colors.ink, fontSize: 15, fontWeight: '700' },
});
