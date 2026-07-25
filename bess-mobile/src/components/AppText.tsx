import { StyleSheet, Text, type TextProps, type TextStyle } from "react-native";

// Ports the mockup's global `.aura { font-family: 'Instrument Sans' }` rule.
// RN styles don't cascade, so every text element needs this explicitly —
// and RN's Text is a plain function component, so the classic
// `Text.defaultProps = ...` trick is a silent no-op under React 19 (defaultProps
// support for function components was removed; only class components keep it).
// This wrapper is the real substitute: swapped in for react-native's Text
// everywhere in this app via `import { AppText as Text }`.
//
// Also resolves fontWeight -> the matching loaded Instrument Sans file
// (400/500/600/700 are separate font families, per @expo-google-fonts) so
// "fontWeight: 700" actually renders the true bold glyphs instead of a
// synthetic/faux bold — this is the one chokepoint every <Text> goes
// through, so it's free to get right here instead of at each call site.
const FAMILY_BY_WEIGHT: Record<string, string> = {
  "400": "InstrumentSans_400Regular",
  normal: "InstrumentSans_400Regular",
  "500": "InstrumentSans_500Medium",
  "600": "InstrumentSans_600SemiBold",
  "700": "InstrumentSans_700Bold",
  bold: "InstrumentSans_700Bold",
};

export function AppText({ style, ...rest }: TextProps) {
  const flat = StyleSheet.flatten(style) as TextStyle | undefined;
  const weightKey = flat?.fontWeight ? String(flat.fontWeight) : "400";
  const family = FAMILY_BY_WEIGHT[weightKey] ?? "InstrumentSans_400Regular";
  return <Text style={[{ fontFamily: family }, style]} {...rest} />;
}
