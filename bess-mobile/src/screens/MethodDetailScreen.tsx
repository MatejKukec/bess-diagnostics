import { ActivityIndicator, ScrollView, View } from "react-native";
import { AppText as Text } from "../components/AppText";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";
import { AlertTriangle, CheckCircle2 } from "lucide-react-native";
import { useTheme } from "../theme/theme";
import { useSimulator } from "../api/useSimulator";
import { useMethodHistory } from "../api/useMethodHistory";
import { Badge } from "../components/Badge";
import { TrendArrow } from "../components/TrendArrow";
import { LineChart } from "../components/charts/LineChart";
import type { RootStackParamList } from "../navigation/types";

type Props = NativeStackScreenProps<RootStackParamList, "MethodDetail">;

export function MethodDetailScreen({ route }: Props) {
  const { theme } = useTheme();
  const { methodId } = route.params;
  const { methods } = useSimulator();
  const method = methods.find((m) => m.id === methodId);
  const history = useMethodHistory(methodId, "7d");

  if (!method) {
    return (
      <View style={{ flex: 1, backgroundColor: theme.bg, alignItems: "center", justifyContent: "center" }}>
        <ActivityIndicator color={theme.accent} />
      </View>
    );
  }

  const accent = method.watch ? theme.warning : theme.success;

  return (
    <ScrollView style={{ flex: 1, backgroundColor: theme.bg }} contentContainerStyle={{ padding: 16 }}>
      <View style={{ backgroundColor: theme.card, borderRadius: 12, borderWidth: 1, borderColor: theme.border, padding: 20 }}>
        <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8, flexShrink: 1 }}>
            {method.watch ? <AlertTriangle size={20} color={accent} /> : <CheckCircle2 size={20} color={accent} />}
            <Text style={{ fontSize: 16, fontWeight: "600", color: theme.text, flexShrink: 1 }}>{method.label}</Text>
          </View>
          {method.watch && <Badge label="Watch" variant="warning" />}
        </View>

        <View style={{ marginTop: 16, flexDirection: "row", alignItems: "baseline", gap: 8 }}>
          <Text style={{ fontSize: 36, fontWeight: "700", color: theme.text }}>{method.value}</Text>
          <TrendArrow trend={method.trend} />
        </View>
        <Text style={{ fontSize: 12, color: theme.text2, marginTop: 4 }}>{method.rangeLabel}</Text>

        <Text style={{ fontSize: 14, color: theme.text, marginTop: 16, lineHeight: 20 }}>{method.message}</Text>

        <View style={{ marginTop: 16 }}>
          <Text style={{ fontSize: 11, fontWeight: "700", letterSpacing: 1, color: theme.text2, textTransform: "uppercase" }}>
            Last 7 days
          </Text>
          <View style={{ marginTop: 8, alignItems: "center" }}>
            {history.loading ? (
              <ActivityIndicator color={theme.accent} style={{ height: 100 }} />
            ) : history.points.length > 1 ? (
              <LineChart series={[{ data: history.points.map((p) => p.v), color: accent }]} width={288} height={100} />
            ) : (
              <Text style={{ fontSize: 12, color: theme.text2, paddingVertical: 32 }}>Not enough history yet.</Text>
            )}
          </View>
        </View>

        <View style={{ marginTop: 16, padding: 12, backgroundColor: theme.chip, borderRadius: 8 }}>
          <Text style={{ fontSize: 14, color: theme.text }}>
            <Text style={{ fontWeight: "600" }}>Recommended: </Text>
            {method.action}
          </Text>
        </View>
      </View>
    </ScrollView>
  );
}
