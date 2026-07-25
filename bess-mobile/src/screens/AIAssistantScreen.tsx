import { useRef, useState } from "react";
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, ScrollView, TextInput, View } from "react-native";
import { AppText as Text } from "../components/AppText";
import { FileText, Send, Sparkles } from "lucide-react-native";
import { useTheme } from "../theme/theme";
import { api, ApiError } from "../api/client";
import { CitationTag } from "../components/CitationTag";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  citations?: string[];
}

let nextId = 0;
function newId(): string {
  nextId += 1;
  return `msg-${nextId}`;
}

// FINAL spec §5.4 item 7 — pinned scope line, built as-is (docs/tool-calling
// grounding described alongside it are items 2/3, not built this pass).
const SCOPE_LINE = "Grounded in this system's telemetry + docs";

export function AIAssistantScreen() {
  const { theme } = useTheme();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [draftNote, setDraftNote] = useState(false);
  const scrollRef = useRef<ScrollView>(null);

  async function send() {
    const question = input.trim();
    if (!question || sending) return;
    setInput("");
    setMessages((m) => [...m, { id: newId(), role: "user", text: question }]);
    setSending(true);
    try {
      const { answer, citations } = await api.ask(question);
      setMessages((m) => [...m, { id: newId(), role: "assistant", text: answer, citations }]);
    } catch (e) {
      const text = e instanceof ApiError ? e.message : "Something went wrong answering that — try again.";
      setMessages((m) => [...m, { id: newId(), role: "assistant", text }]);
    } finally {
      setSending(false);
      requestAnimationFrame(() => scrollRef.current?.scrollToEnd({ animated: true }));
    }
  }

  return (
    <KeyboardAvoidingView
      style={{ flex: 1, backgroundColor: theme.bg }}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
      keyboardVerticalOffset={Platform.OS === "ios" ? 88 : 0}
    >
      <View style={{ paddingHorizontal: 16, paddingTop: 8, flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
        <View style={{ flexShrink: 1, backgroundColor: theme.chip, borderRadius: 999, paddingVertical: 6, paddingHorizontal: 12 }}>
          <Text style={{ fontSize: 11, fontWeight: "600", color: theme.text2 }}>{SCOPE_LINE}</Text>
        </View>
        <Pressable
          onPress={() => setDraftNote(true)}
          accessibilityRole="button"
          accessibilityLabel="Draft report"
          style={{ minHeight: 48, minWidth: 48, alignItems: "center", justifyContent: "center", flexDirection: "row", gap: 6, paddingHorizontal: 10, borderRadius: 10, borderWidth: 1, borderColor: theme.border }}
        >
          <FileText size={16} color={theme.text2} />
        </Pressable>
      </View>
      {draftNote && (
        <Text style={{ fontSize: 12, color: theme.text2, paddingHorizontal: 16, marginTop: 4 }}>
          Report drafting is coming soon.
        </Text>
      )}

      <ScrollView
        ref={scrollRef}
        style={{ flex: 1 }}
        contentContainerStyle={{ padding: 16, gap: 12 }}
        onContentSizeChange={() => scrollRef.current?.scrollToEnd({ animated: true })}
      >
        {messages.length === 0 && (
          <View style={{ alignItems: "center", paddingVertical: 32, gap: 8 }}>
            <Sparkles size={24} color={theme.text2} />
            <Text style={{ fontSize: 13, color: theme.text2, textAlign: "center", maxWidth: 260 }}>
              Ask about your system's health, a flagged method, or overall status.
            </Text>
          </View>
        )}
        {messages.map((m) => (
          <View key={m.id} style={{ alignItems: m.role === "user" ? "flex-end" : "flex-start", gap: 6 }}>
            <View
              style={{
                maxWidth: "85%",
                backgroundColor: m.role === "user" ? theme.accent : theme.card,
                borderWidth: m.role === "user" ? 0 : 1,
                borderColor: theme.border,
                borderRadius: 14,
                paddingVertical: 10,
                paddingHorizontal: 14,
              }}
            >
              <Text style={{ fontSize: 14, lineHeight: 20, color: m.role === "user" ? theme.bg : theme.text }}>{m.text}</Text>
            </View>
            {m.citations && m.citations.length > 0 && (
              <View style={{ flexDirection: "row", gap: 6, flexWrap: "wrap" }}>
                {m.citations.map((c) => (
                  <CitationTag key={c} label={c} />
                ))}
              </View>
            )}
          </View>
        ))}
        {sending && <ActivityIndicator color={theme.accent} style={{ alignSelf: "flex-start" }} />}
      </ScrollView>

      <View style={{ flexDirection: "row", gap: 8, padding: 16, paddingTop: 8, alignItems: "center" }}>
        <TextInput
          value={input}
          onChangeText={setInput}
          placeholder="Ask a question…"
          placeholderTextColor={theme.text2}
          onSubmitEditing={send}
          returnKeyType="send"
          accessibilityLabel="Ask a question"
          style={{
            flex: 1,
            minHeight: 48,
            backgroundColor: theme.card,
            borderWidth: 1,
            borderColor: theme.border,
            borderRadius: 24,
            paddingHorizontal: 16,
            color: theme.text,
            fontSize: 14,
          }}
        />
        <Pressable
          onPress={send}
          disabled={sending || !input.trim()}
          accessibilityRole="button"
          accessibilityLabel="Send"
          style={{
            width: 48,
            height: 48,
            borderRadius: 24,
            backgroundColor: theme.accent,
            opacity: sending || !input.trim() ? 0.5 : 1,
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          <Send size={18} color={theme.bg} />
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}
