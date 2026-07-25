import { ActivityIndicator, ScrollView, View } from "react-native";
import { AppText as Text } from "../components/AppText";
import { useNavigation } from "@react-navigation/native";
import { useTheme } from "../theme/theme";
import { useSimulator } from "../api/useSimulator";
import { MethodTile } from "../components/MethodTile";
import type { TabScreenNavigationProp } from "../navigation/types";

export function DetailsScreen() {
  const { theme } = useTheme();
  const navigation = useNavigation<TabScreenNavigationProp<"Details">>();
  const { methods, loading, error } = useSimulator();

  if (loading && methods.length === 0) {
    return (
      <View style={{ flex: 1, backgroundColor: theme.bg, alignItems: "center", justifyContent: "center" }}>
        <ActivityIndicator color={theme.accent} />
      </View>
    );
  }

  if (error && methods.length === 0) {
    return (
      <View style={{ flex: 1, backgroundColor: theme.bg, alignItems: "center", justifyContent: "center", padding: 24 }}>
        <Text style={{ color: theme.text, fontSize: 15, fontWeight: "600", textAlign: "center" }}>Can't reach the simulator</Text>
        <Text style={{ color: theme.text2, fontSize: 13, textAlign: "center", marginTop: 8 }}>{error}</Text>
      </View>
    );
  }

  // 3-per-row grid — methods render in API order (m1..m9); the old mockup's
  // array order was arbitrary (m8 first, to spotlight the demo scenario).
  const rows: (typeof methods)[] = [];
  for (let i = 0; i < methods.length; i += 3) rows.push(methods.slice(i, i + 3));

  return (
    <ScrollView style={{ flex: 1, backgroundColor: theme.bg }} contentContainerStyle={{ padding: 16, gap: 8 }}>
      {rows.map((row, i) => (
        <View key={i} style={{ flexDirection: "row", gap: 8 }}>
          {row.map((m) => (
            <MethodTile
              key={m.id}
              method={m}
              onPress={() => navigation.navigate("MethodDetail", { methodId: m.id, methodShort: m.short })}
            />
          ))}
        </View>
      ))}
    </ScrollView>
  );
}
