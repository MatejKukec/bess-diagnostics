import { View } from "react-native";
import { AppText as Text } from "./AppText";
import { useTheme } from "../theme/theme";

export function CitationTag({ label }: { label: string }) {
  const { theme } = useTheme();
  return (
    <View style={{ backgroundColor: theme.chip, borderRadius: 999, paddingVertical: 3, paddingHorizontal: 8 }}>
      <Text style={{ fontSize: 11, fontWeight: "600", color: theme.text2 }}>{label}</Text>
    </View>
  );
}
