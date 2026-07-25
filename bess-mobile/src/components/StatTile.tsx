import { View } from "react-native";
import { AppText as Text } from "./AppText";
import type { LucideIcon } from "lucide-react-native";
import { useTheme } from "../theme/theme";

interface StatTileProps {
  icon: LucideIcon;
  label: string;
  value: string;
}

export function StatTile({ icon: Icon, label, value }: StatTileProps) {
  const { theme } = useTheme();
  return (
    <View style={{ backgroundColor: theme.card, borderRadius: 12, borderWidth: 1, borderColor: theme.border, padding: 16, flex: 1 }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
        <Icon size={14} color={theme.accent} />
        <Text style={{ fontSize: 12, color: theme.text2 }}>{label}</Text>
      </View>
      <Text style={{ fontSize: 20, fontWeight: "600", color: theme.text, marginTop: 4 }}>{value}</Text>
    </View>
  );
}
