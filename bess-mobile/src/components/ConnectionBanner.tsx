import { View } from "react-native";
import { AppText as Text } from "./AppText";
import { WifiOff } from "lucide-react-native";
import { useTheme } from "../theme/theme";

export function ConnectionBanner() {
  const { theme } = useTheme();
  return (
    <View
      style={{
        marginHorizontal: 16,
        backgroundColor: theme.chip,
        borderRadius: 8,
        borderWidth: 1,
        borderColor: theme.warning,
        paddingVertical: 10,
        paddingHorizontal: 12,
        flexDirection: "row",
        alignItems: "center",
        gap: 8,
      }}
    >
      <WifiOff size={16} color={theme.warning} />
      <Text style={{ fontSize: 13, fontWeight: "600", color: theme.text }}>Not connected — showing last known data</Text>
    </View>
  );
}
