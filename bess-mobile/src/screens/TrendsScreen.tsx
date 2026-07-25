import { useEffect, useState } from "react";
import { Pressable, ScrollView, View } from "react-native";
import { AppText as Text } from "../components/AppText";
import { useTheme } from "../theme/theme";
import { useSimulator } from "../api/useSimulator";
import { api } from "../api/client";
import { LineChart, type ChartSeries } from "../components/charts/LineChart";
import type { HistoryPoint, HistoryRange } from "../types";

const RANGES: HistoryRange[] = ["7d", "30d", "90d", "1yr"];
const RANGE_LABEL: Record<HistoryRange, string> = { "7d": "7D", "30d": "30D", "90d": "90D", "1yr": "1Y" };
const DEFAULT_SELECTED = ["m8", "m5"];

function Chip({ label, active, onPress }: { label: string; active: boolean; onPress: () => void }) {
  const { theme } = useTheme();
  return (
    <Pressable
      onPress={onPress}
      style={{
        backgroundColor: active ? theme.accent : theme.chip,
        borderRadius: 999,
        paddingVertical: 6,
        paddingHorizontal: 12,
      }}
    >
      <Text style={{ fontSize: 12, fontWeight: "600", color: active ? theme.bg : theme.text2 }}>{label}</Text>
    </Pressable>
  );
}

function EmptyCard({ title, note }: { title: string; note: string }) {
  const { theme } = useTheme();
  return (
    <View style={{ backgroundColor: theme.card, borderRadius: 12, borderWidth: 1, borderColor: theme.border, padding: 16 }}>
      <Text style={{ fontSize: 11, fontWeight: "700", letterSpacing: 1, color: theme.text2, textTransform: "uppercase" }}>
        {title}
      </Text>
      <Text style={{ fontSize: 13, color: theme.text2, marginTop: 8, lineHeight: 18 }}>{note}</Text>
    </View>
  );
}

function useMethodsHistory(ids: string[], range: HistoryRange) {
  const [data, setData] = useState<Record<string, HistoryPoint[]>>({});
  const key = ids.join(",");

  useEffect(() => {
    let cancelled = false;
    if (ids.length === 0) {
      setData({});
      return;
    }
    Promise.all(ids.map((id) => api.methodHistory(id, range).then((h): [string, HistoryPoint[]] => [id, h.points])))
      .then((entries) => {
        if (!cancelled) setData(Object.fromEntries(entries));
      })
      .catch(() => {
        // lean: overlay chart just stays on its last-good data; not worth a dedicated error UI here.
      });
    return () => {
      cancelled = true;
    };
    // `key` (joined ids) is the real dependency here, not the `ids` array identity.
  }, [key, range]);

  return data;
}

export function TrendsScreen() {
  const { theme } = useTheme();
  const { methods } = useSimulator();
  const [range, setRange] = useState<HistoryRange>("7d");
  const [selected, setSelected] = useState<string[]>(DEFAULT_SELECTED);
  const historyById = useMethodsHistory(selected, range);

  const palette = [theme.accent, theme.warning, theme.success];

  function toggleSelect(id: string) {
    setSelected((sel) => {
      if (sel.includes(id)) return sel.filter((x) => x !== id);
      if (sel.length >= 3) return sel;
      return [...sel, id];
    });
  }

  const overlaySeries: ChartSeries[] = selected
    .map((id, i): ChartSeries | null => {
      const points = historyById[id];
      if (!points || points.length < 2) return null;
      return { data: points.map((p) => p.v), color: palette[i % palette.length] ?? theme.accent };
    })
    .filter((s): s is ChartSeries => s !== null);

  return (
    <ScrollView style={{ flex: 1, backgroundColor: theme.bg }} contentContainerStyle={{ padding: 16, gap: 16 }}>
      <EmptyCard
        title="Health Score history"
        note="Not available from the simulator yet — there's no GET /api/health-score/history endpoint. See ISSUES.md."
      />

      <View style={{ backgroundColor: theme.card, borderRadius: 12, borderWidth: 1, borderColor: theme.border, padding: 16 }}>
        <Text style={{ fontSize: 11, fontWeight: "700", letterSpacing: 1, color: theme.text2, textTransform: "uppercase" }}>
          Overlay comparison
        </Text>
        <View style={{ flexDirection: "row", gap: 6, marginTop: 8 }}>
          {RANGES.map((r) => (
            <Chip key={r} label={RANGE_LABEL[r]} active={range === r} onPress={() => setRange(r)} />
          ))}
        </View>
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: 10, marginBottom: 12 }}>
          {methods.map((m) => (
            <Chip key={m.id} label={m.short} active={selected.includes(m.id)} onPress={() => toggleSelect(m.id)} />
          ))}
        </View>
        <View style={{ alignItems: "center" }}>
          {overlaySeries.length > 0 ? (
            <LineChart series={overlaySeries} />
          ) : (
            <Text style={{ fontSize: 12, color: theme.text2, paddingVertical: 32 }}>Pick up to 3 methods to compare.</Text>
          )}
        </View>
      </View>

      <EmptyCard
        title="Depth-of-discharge cycles"
        note="Not available from the simulator yet — M6 exposes a single cumulative damage fraction, not per-bin cycle counts. See ISSUES.md."
      />
    </ScrollView>
  );
}
