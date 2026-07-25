import { useLayoutEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, View } from "react-native";
import { AppText as Text } from "../components/AppText";
import { useNavigation } from "@react-navigation/native";
import { Battery, Bell, ChevronRight, Clock, Settings as SettingsIcon, Thermometer, Zap } from "lucide-react-native";
import { useTheme } from "../theme/theme";
import { useSimulator } from "../api/useSimulator";
import { ScoreRing } from "../components/ScoreRing";
import { StatTile } from "../components/StatTile";
import { IssuesSheet } from "../components/IssuesSheet";
import { SettingsModal } from "../components/SettingsModal";
import { ConnectionBanner } from "../components/ConnectionBanner";
import { IconButton } from "../components/IconButton";
import { issueLabel, formatPowerFlow, formatRuntime, formatSoc, formatPackTemp } from "../utils/format";
import type { TabScreenNavigationProp } from "../navigation/types";

export function HomeScreen() {
  const { theme } = useTheme();
  const navigation = useNavigation<TabScreenNavigationProp<"Home">>();
  const { healthScore, homeStats, methods, connected, loading, error } = useSimulator();
  const [issuesOpen, setIssuesOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);

  // FINAL spec §5.1: header is page title + gear icon only, gear opens Settings.
  useLayoutEffect(() => {
    navigation.setOptions({
      headerRight: () => (
        <View style={{ marginRight: 12 }}>
          <IconButton accessibilityLabel="Settings" onPress={() => setSettingsOpen(true)}>
            <SettingsIcon size={20} color={theme.text} />
          </IconButton>
        </View>
      ),
    });
  }, [navigation, theme]);

  const issueCount = methods.filter((m) => m.watch).length;

  function openMethod(methodId: string) {
    setIssuesOpen(false);
    const method = methods.find((m) => m.id === methodId);
    navigation.navigate("MethodDetail", { methodId, methodShort: method?.short });
  }

  if (loading && !healthScore) {
    return (
      <View style={{ flex: 1, backgroundColor: theme.bg, alignItems: "center", justifyContent: "center" }}>
        <ActivityIndicator color={theme.accent} />
      </View>
    );
  }

  if (error && !healthScore) {
    return (
      <View style={{ flex: 1, backgroundColor: theme.bg, alignItems: "center", justifyContent: "center", padding: 24 }}>
        <Text style={{ color: theme.text, fontSize: 15, fontWeight: "600", textAlign: "center" }}>Can't reach the simulator</Text>
        <Text style={{ color: theme.text2, fontSize: 13, textAlign: "center", marginTop: 8 }}>{error}</Text>
      </View>
    );
  }

  const stats = homeStats
    ? [
        { icon: Battery, label: "State of charge", value: formatSoc(homeStats.soc) },
        { icon: Zap, label: "Power flow", value: formatPowerFlow(homeStats.powerFlowW) },
        { icon: Thermometer, label: "Pack temperature", value: formatPackTemp(homeStats.packTempC) },
        { icon: Clock, label: "Runtime remaining", value: formatRuntime(homeStats.runtimeMin) },
      ]
    : [];

  return (
    <ScrollView
      style={{ flex: 1, backgroundColor: theme.bg }}
      contentContainerStyle={{ paddingTop: 8, paddingBottom: 16, gap: 12 }}
    >
      {!connected && !loading && <ConnectionBanner />}

      <View style={{ marginHorizontal: 16, backgroundColor: theme.card, borderRadius: 12, borderWidth: 1, borderColor: theme.border, padding: 20 }}>
        <Text style={{ fontSize: 11, fontWeight: "700", letterSpacing: 1, color: theme.text2, textTransform: "uppercase" }}>
          BESS Health Score
        </Text>
        <View style={{ alignItems: "center", paddingVertical: 12 }}>
          <ScoreRing score={healthScore?.score ?? 0} />
        </View>
        <Pressable
          onPress={() => setIssuesOpen(true)}
          accessibilityRole="button"
          style={{
            minHeight: 52,
            backgroundColor: theme.chip,
            borderRadius: 8,
            paddingHorizontal: 12,
            flexDirection: "row",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <Bell size={16} color={issueCount > 0 ? theme.warning : theme.text2} />
            <Text style={{ fontSize: 14, fontWeight: "600", color: theme.text }}>{issueLabel(issueCount)}</Text>
          </View>
          <ChevronRight size={16} color={theme.text2} />
        </Pressable>
      </View>

      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 12, paddingHorizontal: 16 }}>
        <View style={{ flexDirection: "row", gap: 12, width: "100%" }}>
          {stats[0] && <StatTile {...stats[0]} />}
          {stats[1] && <StatTile {...stats[1]} />}
        </View>
        <View style={{ flexDirection: "row", gap: 12, width: "100%" }}>
          {stats[2] && <StatTile {...stats[2]} />}
          {stats[3] && <StatTile {...stats[3]} />}
        </View>
      </View>

      <IssuesSheet visible={issuesOpen} methods={methods} onClose={() => setIssuesOpen(false)} onSelectMethod={openMethod} />
      <SettingsModal visible={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </ScrollView>
  );
}
