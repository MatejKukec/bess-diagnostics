import { ActivityIndicator, Modal, Pressable, ScrollView, View } from "react-native";
import { AppText as Text } from "./AppText";
import { Check, Moon, Sun, X } from "lucide-react-native";
import { useTheme } from "../theme/theme";
import { useScenarios } from "../api/useScenarios";
import type { ThemeMode } from "../theme/theme";

interface SettingsModalProps {
  visible: boolean;
  onClose: () => void;
}

const MODE_OPTIONS: { mode: ThemeMode; label: string; icon: typeof Sun }[] = [
  { mode: "light", label: "Light", icon: Sun },
  { mode: "dark", label: "Dark", icon: Moon },
];

// FINAL spec §4: "centered popup, not a bottom sheet" — deliberately different
// container from IssuesSheet's slide-up sheet.
export function SettingsModal({ visible, onClose }: SettingsModalProps) {
  const { theme, mode, setMode } = useTheme();
  const { scenarios, activeId, loading, activatingId, error, activate } = useScenarios(visible);

  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
      <Pressable
        onPress={onClose}
        style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.4)", alignItems: "center", justifyContent: "center", padding: 24 }}
      >
        <Pressable
          onPress={(e) => e.stopPropagation()}
          style={{ width: "100%", maxWidth: 420, maxHeight: "80%", backgroundColor: theme.card, borderRadius: 16, borderWidth: 1, borderColor: theme.border, padding: 20 }}
        >
          <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 16 }}>
            <Text style={{ fontSize: 16, fontWeight: "600", color: theme.text }}>Settings</Text>
            <Pressable onPress={onClose} accessibilityRole="button" accessibilityLabel="Close" style={{ minWidth: 48, minHeight: 48, alignItems: "flex-end", justifyContent: "center" }}>
              <X size={20} color={theme.text2} />
            </Pressable>
          </View>

          <ScrollView>
            <Text style={{ fontSize: 11, fontWeight: "700", letterSpacing: 1, color: theme.text2, textTransform: "uppercase", marginBottom: 8 }}>
              Display
            </Text>
            <View style={{ flexDirection: "row", gap: 8, marginBottom: 24 }}>
              {MODE_OPTIONS.map(({ mode: m, label, icon: Icon }) => {
                const active = mode === m;
                return (
                  <Pressable
                    key={m}
                    onPress={() => setMode(m)}
                    accessibilityRole="button"
                    accessibilityLabel={`${label} mode${active ? ", selected" : ""}`}
                    style={{
                      flex: 1,
                      minHeight: 48,
                      flexDirection: "row",
                      alignItems: "center",
                      justifyContent: "center",
                      gap: 8,
                      borderRadius: 10,
                      borderWidth: 1,
                      borderColor: active ? theme.accent : theme.border,
                      backgroundColor: active ? theme.chip : "transparent",
                    }}
                  >
                    <Icon size={16} color={active ? theme.accent : theme.text2} />
                    <Text style={{ fontSize: 14, fontWeight: "600", color: active ? theme.text : theme.text2 }}>{label}</Text>
                  </Pressable>
                );
              })}
            </View>

            <Text style={{ fontSize: 11, fontWeight: "700", letterSpacing: 1, color: theme.text2, textTransform: "uppercase", marginBottom: 8 }}>
              Scenario
            </Text>
            {loading ? (
              <ActivityIndicator color={theme.accent} style={{ marginVertical: 16 }} />
            ) : (
              <View style={{ gap: 8 }}>
                {scenarios.map((s) => {
                  const active = s.id === activeId;
                  const activating = activatingId === s.id;
                  return (
                    <Pressable
                      key={s.id}
                      onPress={() => activate(s.id)}
                      disabled={activating}
                      accessibilityRole="button"
                      accessibilityLabel={`${s.name}${active ? ", active" : ""}`}
                      style={{
                        minHeight: 56,
                        borderRadius: 10,
                        borderWidth: 1,
                        borderColor: active ? theme.accent : theme.border,
                        paddingHorizontal: 12,
                        flexDirection: "row",
                        alignItems: "center",
                        justifyContent: "space-between",
                      }}
                    >
                      <View style={{ flexShrink: 1, paddingVertical: 8 }}>
                        <Text style={{ fontSize: 14, fontWeight: "600", color: theme.text }}>{s.name}</Text>
                        <Text style={{ fontSize: 12, color: theme.text2 }}>{s.description}</Text>
                      </View>
                      {activating ? <ActivityIndicator color={theme.accent} /> : active ? <Check size={18} color={theme.accent} /> : null}
                    </Pressable>
                  );
                })}
              </View>
            )}
            {error && <Text style={{ fontSize: 12, color: theme.danger, marginTop: 8 }}>{error}</Text>}
          </ScrollView>
        </Pressable>
      </Pressable>
    </Modal>
  );
}
