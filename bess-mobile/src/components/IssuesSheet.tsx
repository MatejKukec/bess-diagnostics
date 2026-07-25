import { Modal, Pressable, ScrollView, View } from "react-native";
import { AppText as Text } from "./AppText";
import { AlertTriangle, CheckCircle2, ChevronRight, X } from "lucide-react-native";
import { useTheme } from "../theme/theme";
import type { Method } from "../types";

interface IssuesSheetProps {
  visible: boolean;
  methods: Method[];
  onClose: () => void;
  onSelectMethod: (id: string) => void;
}

export function IssuesSheet({ visible, methods, onClose, onSelectMethod }: IssuesSheetProps) {
  const { theme } = useTheme();
  const issues = methods.filter((m) => m.watch);

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <Pressable
        onPress={onClose}
        style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.4)", justifyContent: "flex-end" }}
      >
        <Pressable
          onPress={(e) => e.stopPropagation()}
          style={{ backgroundColor: theme.card, borderTopLeftRadius: 16, borderTopRightRadius: 16, padding: 20, maxHeight: "70%" }}
        >
          <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 16 }}>
            <Text style={{ fontSize: 16, fontWeight: "600", color: theme.text }}>Issues</Text>
            <Pressable onPress={onClose} accessibilityRole="button" accessibilityLabel="Close">
              <X size={20} color={theme.text2} />
            </Pressable>
          </View>

          {issues.length === 0 ? (
            <View style={{ flexDirection: "row", alignItems: "center", gap: 8, paddingVertical: 16 }}>
              <CheckCircle2 size={18} color={theme.success} />
              <Text style={{ fontSize: 14, color: theme.text }}>All systems normal</Text>
            </View>
          ) : (
            <ScrollView>
              {issues.map((m) => (
                <Pressable
                  key={m.id}
                  onPress={() => onSelectMethod(m.id)}
                  style={{
                    backgroundColor: theme.card,
                    borderWidth: 1,
                    borderColor: theme.border,
                    borderRadius: 12,
                    minHeight: 64,
                    paddingHorizontal: 16,
                    marginBottom: 8,
                    flexDirection: "row",
                    alignItems: "center",
                    justifyContent: "space-between",
                  }}
                >
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 8, flexShrink: 1 }}>
                    <AlertTriangle size={18} color={theme.warning} />
                    <View style={{ flexShrink: 1 }}>
                      <Text style={{ fontSize: 14, fontWeight: "600", color: theme.text }}>{m.label}</Text>
                      <Text style={{ fontSize: 12, color: theme.text2 }}>{m.value} · {m.rangeLabel}</Text>
                    </View>
                  </View>
                  <ChevronRight size={16} color={theme.text2} />
                </Pressable>
              ))}
            </ScrollView>
          )}
          <Text style={{ fontSize: 12, color: theme.text2, marginTop: 8 }}>Tap an issue to open it in Details.</Text>
        </Pressable>
      </Pressable>
    </Modal>
  );
}
