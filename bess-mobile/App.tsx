import "./global.css";
import { useCallback, useMemo, useState } from "react";
import { StatusBar } from "expo-status-bar";
import * as SplashScreen from "expo-splash-screen";
import { DarkTheme, DefaultTheme, NavigationContainer, type Theme as NavTheme } from "@react-navigation/native";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import {
  InstrumentSans_400Regular,
  InstrumentSans_500Medium,
  InstrumentSans_600SemiBold,
  InstrumentSans_700Bold,
  useFonts,
} from "@expo-google-fonts/instrument-sans";
import { DARK, LIGHT, ThemeContext, type ThemeMode } from "./src/theme/theme";
import { SimulatorProvider } from "./src/api/useSimulator";
import { RootNavigator } from "./src/navigation/RootNavigator";

SplashScreen.preventAutoHideAsync().catch(() => {});

export default function App() {
  const [fontsLoaded] = useFonts({
    InstrumentSans_400Regular,
    InstrumentSans_500Medium,
    InstrumentSans_600SemiBold,
    InstrumentSans_700Bold,
  });

  // FINAL spec §7: light is the default (outdoor readability); dark toggle
  // lives in Settings, which ships Day 3. Nothing calls setMode yet.
  const [mode, setMode] = useState<ThemeMode>("light");
  const theme = mode === "light" ? LIGHT : DARK;
  const themeContextValue = useMemo(() => ({ theme, mode, setMode }), [theme, mode]);

  const navTheme: NavTheme = useMemo(() => {
    const base = mode === "dark" ? DarkTheme : DefaultTheme;
    return { ...base, colors: { ...base.colors, background: theme.bg, card: theme.card, text: theme.text, border: theme.border, primary: theme.accent } };
  }, [mode, theme]);

  const onLayoutRootView = useCallback(() => {
    if (fontsLoaded) SplashScreen.hideAsync().catch(() => {});
  }, [fontsLoaded]);

  if (!fontsLoaded) return null;

  return (
    <GestureHandlerRootView style={{ flex: 1 }} onLayout={onLayoutRootView}>
      <SafeAreaProvider style={{ flex: 1 }}>
        <ThemeContext.Provider value={themeContextValue}>
          <SimulatorProvider>
            <StatusBar style={mode === "light" ? "dark" : "light"} />
            <NavigationContainer theme={navTheme}>
              <RootNavigator />
            </NavigationContainer>
          </SimulatorProvider>
        </ThemeContext.Provider>
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}
