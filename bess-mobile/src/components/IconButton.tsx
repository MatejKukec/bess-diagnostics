import { Pressable, type GestureResponderEvent } from "react-native";
import type { ReactNode } from "react";
import { useTheme } from "../theme/theme";

interface IconButtonProps {
  onPress?: (e: GestureResponderEvent) => void;
  accessibilityLabel: string;
  children: ReactNode;
}

// FINAL spec §7: touch targets 48-56px. The original mockup's CSS had a 40px
// .iconbtn — a leftover from before that constraint was written down. Sized
// to the spec here, not the mockup's incidental pixel value.
export function IconButton({ onPress, accessibilityLabel, children }: IconButtonProps) {
  const { theme } = useTheme();
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      style={{
        width: 48,
        height: 48,
        borderRadius: 12,
        backgroundColor: theme.card,
        borderWidth: 1,
        borderColor: theme.border,
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      {children}
    </Pressable>
  );
}
