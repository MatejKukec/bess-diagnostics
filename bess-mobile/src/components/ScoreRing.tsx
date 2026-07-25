import Svg, { Circle, Text as SvgText } from "react-native-svg";
import { useTheme } from "../theme/theme";
import { bandFor } from "../utils/format";

const SIZE = 152;
const CENTER = 76;
const R = 64;
const STROKE = 11;
const CIRC = 2 * Math.PI * R;

export function ScoreRing({ score }: { score: number }) {
  const { theme } = useTheme();
  const band = bandFor(score);
  const progress = CIRC * (Math.max(0, Math.min(100, score)) / 100);
  const strokeColor = theme[band.colorKey];

  return (
    <Svg width={SIZE} height={SIZE} viewBox={`0 0 ${SIZE} ${SIZE}`}>
      <Circle cx={CENTER} cy={CENTER} r={R} stroke={theme.border} strokeWidth={STROKE} fill="none" />
      <Circle
        cx={CENTER}
        cy={CENTER}
        r={R}
        stroke={strokeColor}
        strokeWidth={STROKE}
        fill="none"
        strokeDasharray={`${progress} ${CIRC}`}
        strokeLinecap="round"
        transform={`rotate(-90 ${CENTER} ${CENTER})`}
      />
      <SvgText x={CENTER} y={84} textAnchor="middle" fontSize={40} fontFamily="InstrumentSans_700Bold" fill={theme.text}>
        {Math.round(score)}
      </SvgText>
      <SvgText x={CENTER} y={104} textAnchor="middle" fontSize={13} fontFamily="InstrumentSans_600SemiBold" fill={theme.text2}>
        /100
      </SvgText>
    </Svg>
  );
}
