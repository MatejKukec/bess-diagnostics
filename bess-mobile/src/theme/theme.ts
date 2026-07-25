import { createContext, useContext } from "react";

export interface Theme {
  bg: string;
  card: string;
  border: string;
  text: string;
  text2: string;
  chip: string;
  accent: string;
  warning: string;
  success: string;
  danger: string;
}

export type ThemeMode = "light" | "dark";

// Ported 1:1 from HomeApp.jsx's DARK/LIGHT CSS-var objects (Aura tokens).
// Light's text2 is intentionally darker than dark mode's #A6A9B1 — needed to
// hit 4.5:1 contrast on a white card (FINAL spec §7).
export const DARK: Theme = {
  bg: "#0C0D10",
  card: "#17191E",
  border: "#232630",
  text: "#F5F5F7",
  text2: "#A6A9B1",
  chip: "#20232B",
  accent: "#4AC3FF",
  warning: "#F58220",
  success: "#3DDC84",
  danger: "#FF4C49",
};

export const LIGHT: Theme = {
  bg: "#F5F5F7",
  card: "#FFFFFF",
  border: "#E3E5E9",
  text: "#0C0D10",
  text2: "#5A5D66",
  chip: "#EDEFF2",
  accent: "#4AC3FF",
  warning: "#F58220",
  success: "#3DDC84",
  danger: "#FF4C49",
};

interface ThemeContextValue {
  theme: Theme;
  mode: ThemeMode;
  setMode: (mode: ThemeMode) => void;
}

// lean: no-op setter as the default — real setter comes from the provider in
// App.tsx. Settings screen (Day 3) will call setMode(); nothing calls it yet.
export const ThemeContext = createContext<ThemeContextValue>({
  theme: LIGHT,
  mode: "light",
  setMode: () => {},
});

export function useTheme(): ThemeContextValue {
  return useContext(ThemeContext);
}
