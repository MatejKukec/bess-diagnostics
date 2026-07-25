import { Minus, TrendingDown, TrendingUp } from "lucide-react-native";
import { useTheme } from "../theme/theme";
import type { Method } from "../types";

export function TrendArrow({ trend }: { trend: Method["trend"] }) {
  const { theme } = useTheme();
  if (trend === "up") return <TrendingUp size={14} color={theme.text2} />;
  if (trend === "down") return <TrendingDown size={14} color={theme.text2} />;
  return <Minus size={14} color={theme.text2} />;
}
