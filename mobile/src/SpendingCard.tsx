import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { Text } from './AppText';
import type { Strings } from './i18n';
import { colors } from './theme';
import type { Spending } from './types';

/** How many practice days the OpenAI budget still allows; the amounts are one tap away. */
export function SpendingCard({ spending, t }: { spending: Spending; t: Strings }) {
  const [open, setOpen] = useState(false);
  const { state, limit, left, practice } = spending;
  const alert = state === 'near' || state === 'reached';
  const share = limit ? Math.min(spending.spent / limit, 1) : 0;
  const daysLeft = practice?.days_left ?? null;
  const rows: [string, number | null][] = [
    [t.spendToday, spending.today],
    [t.spendChat, spending.chat],
    [t.spendReview, spending.review],
    [t.spendOther, spending.other],
    [t.spendElsewhere, spending.elsewhere >= 0.00005 ? spending.elsewhere : null],
    [t.spendPerCall, spending.per_call],
  ];

  /** "1 January", from the date parts: new Date('2027-01-01') would be the day before in the west. */
  function resetDay(iso: string) {
    const [year = 0, month = 1, day = 1] = iso.split('-').map(Number);
    return new Date(year, month - 1, day).toLocaleDateString(t.locale, { day: 'numeric', month: 'long' });
  }

  return (
    <View style={c.card}>
      <Text style={c.title}>{t.spendTitle}</Text>
      {practice && daysLeft !== null && state !== 'reached' ? (
        <>
          <Text style={c.main}>{t.spendDaysLeft(daysLeft)}</Text>
          {daysLeft >= 1 ? (
            <Text style={c.text}>
              {daysLeft >= practice.days_to_reset
                ? t.spendUntilReset(resetDay(practice.resets_on))
                : t.spendRunsOut(daysLeft, resetDay(practice.resets_on))}
            </Text>
          ) : null}
        </>
      ) : null}
      {practice ? <Text style={c.text}>{t.spendAllMonth(t.money(practice.per_month, 2))}</Text> : <Text style={c.text}>{t.spendNoPractice}</Text>}
      {limit !== null ? (
        <View
          accessibilityRole="progressbar"
          accessibilityValue={{ min: 0, max: 100, now: Math.round(share * 100) }}
          style={c.track}
        >
          <View style={[c.fill, alert && c.fillAlert, { width: `${share * 100}%` }]} />
        </View>
      ) : null}
      <Text style={c.amount}>
        {t.money(spending.spent, 4)}
        {limit !== null && left !== null ? ` ${t.spendOf(t.money(limit, 2))}, ${t.spendLeft(t.money(left, 4))}` : ''}
      </Text>
      {state !== 'ok' ? <Text style={c.warning}>{t.spendWarnings[state]}</Text> : null}
      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: open }}
        onPress={() => setOpen(!open)}
        style={c.more}
      >
        <Text style={c.moreText}>{open ? t.spendLess : t.spendMore}</Text>
      </Pressable>
      {open ? (
        <>
          {practice ? (
            <Text style={c.note}>
              {t.spendPerDay(t.money(practice.per_day, 4), practice.days_counted, String(Math.round(practice.calls_per_day * 10) / 10))}
            </Text>
          ) : null}
          <View>
            {rows.map(([name, value]) => value === null ? null : (
              <View key={name} style={c.row}>
                <Text style={c.rowName}>{name}</Text>
                <Text style={c.rowValue}>{t.money(value, 4)}</Text>
              </View>
            ))}
          </View>
          <Text style={c.note}>{t.spendSources[spending.origin]}</Text>
        </>
      ) : null}
    </View>
  );
}

const c = StyleSheet.create({
  card: { backgroundColor: '#FFF', borderWidth: 1, borderColor: colors.border, borderRadius: 10, padding: 12, gap: 6 },
  title: { color: colors.muted, fontSize: 14, fontWeight: '700' },
  main: { color: colors.ink, fontSize: 22, fontWeight: '800', lineHeight: 28 },
  text: { color: colors.ink, fontSize: 15, lineHeight: 21 },
  track: { height: 10, borderRadius: 5, backgroundColor: colors.purpleSoft, overflow: 'hidden', marginTop: 6 },
  fill: { height: '100%', backgroundColor: colors.purple },
  fillAlert: { backgroundColor: colors.coral },
  amount: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  note: { color: colors.muted, fontSize: 13, lineHeight: 18 },
  warning: { color: '#A33232', backgroundColor: '#FCECEC', fontSize: 14, fontWeight: '700', padding: 10, borderRadius: 10 },
  more: { minHeight: 44, justifyContent: 'center' },
  moreText: { color: colors.purple, fontSize: 15, fontWeight: '800' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 38, borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: colors.border },
  rowName: { color: colors.muted, fontSize: 14, flex: 1 },
  rowValue: { color: colors.ink, fontSize: 15, fontWeight: '700' },
});
