import { Fragment } from "react";
import Svg, { Rect, Text as SvgText } from "react-native-svg";

export interface ChartBin {
  label: string;
  value: number;
}

interface BarChartProps {
  bins: ChartBin[];
  color: string;
  textColor: string;
}

const W = 296;
const H = 92;
const PAD = 4;
const GAP = 10;

export function BarChart({ bins, color, textColor }: BarChartProps) {
  const max = Math.max(...bins.map((b) => b.value), 1);
  const barW = (W - 2 * PAD - GAP * (bins.length - 1)) / bins.length;
  return (
    <Svg width={W} height={H + 34}>
      {bins.map((b, i) => {
        const barH = (b.value / max) * H;
        const x = PAD + i * (barW + GAP);
        const y = H - barH;
        return (
          <Fragment key={b.label}>
            <SvgText x={x + barW / 2} y={y - 6} textAnchor="middle" fontSize={10} fontFamily="InstrumentSans_600SemiBold" fill={textColor}>
              {b.value}
            </SvgText>
            <Rect x={x} y={y} width={barW} height={barH} rx={4} fill={color} />
            <SvgText x={x + barW / 2} y={H + 18} textAnchor="middle" fontSize={9} fill={textColor}>
              {b.label}
            </SvgText>
          </Fragment>
        );
      })}
    </Svg>
  );
}
