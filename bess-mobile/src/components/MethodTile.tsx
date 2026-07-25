import { Pressable } from "react-native";
import { AppText as Text } from "./AppText";
import { AlertTriangle, CheckCircle2 } from "lucide-react-native";
import { useTheme } from "../theme/theme";
import type { Method } from "../types";

interface MethodTileProps {
  method: Method;
  onPress: () => void;
}

export function MethodTile({ method, onPress }: MethodTileProps) {
  const { theme } = useTheme();
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={`${method.short}, ${method.value}${method.watch ? ", needs attention" : ""}`}
      style={{
        backgroundColor: theme.card,
        borderRadius: 12,
        borderWidth: 1,
        borderColor: theme.border,
        padding: 12,
        alignItems: "center",
        justifyContent: "center",
        gap: 6,
        minHeight: 92,
        flex: 1,
      }}
    >
      {method.watch ? (
        <AlertTriangle size={18} color={theme.warning} />
      ) : (
        <CheckCircle2 size={18} color={theme.text2} />
      )}
      <Text style={{ fontSize: 12, fontWeight: "500", color: theme.text, textAlign: "center" }}>{method.short}</Text>
      <Text style={{ fontSize: 14, fontWeight: "600", color: theme.text }}>{method.value}</Text>
    </Pressable>
  );
}
