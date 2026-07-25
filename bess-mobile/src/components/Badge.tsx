import { View } from "react-native";
import { AppText as Text } from "./AppText";
import { useTheme } from "../theme/theme";

interface BadgeProps {
  label: string;
  variant: "success" | "warning" | "danger";
}

export function Badge({ label, variant }: BadgeProps) {
  const { theme } = useTheme();
  const bg = theme[variant];
  const color = variant === "success" ? theme.bg : "#FFFFFF";
  return (
    <View style={{ backgroundColor: bg, borderRadius: 999, paddingVertical: 3, paddingHorizontal: 9 }}>
      <Text style={{ color, fontWeight: "700", fontSize: 12, letterSpacing: 0.2 }}>{label}</Text>
    </View>
  );
}
