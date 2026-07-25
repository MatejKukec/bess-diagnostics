import { Fragment } from "react";
import Svg, { Circle, Line, Path, Polyline } from "react-native-svg";

export interface ChartSeries {
  data: number[];
  color: string;
}

interface LineChartProps {
  series: ChartSeries[];
  width?: number;
  height?: number;
}

const GRID_LINES = [0.25, 0.5, 0.75];
const PAD = 8;

// Each series is normalized to its own min/max — this compares shape /
// correlation across series, not absolute magnitude (see TrendsScreen).
export function LineChart({ series, width = 296, height = 130 }: LineChartProps) {
  return (
    <Svg width={width} height={height}>
      {GRID_LINES.map((f) => {
        const y = PAD + f * (height - 2 * PAD);
        return <Line key={f} x1={PAD} x2={width - PAD} y1={y} y2={y} stroke="#232630" strokeWidth={1} />;
      })}
      {series.map((s, si) => {
        if (s.data.length === 0) return null;
        const min = Math.min(...s.data);
        const max = Math.max(...s.data);
        const range = max - min || 1;
        const pts = s.data.map((d, i): [number, number] => [
          PAD + (i * (width - 2 * PAD)) / Math.max(s.data.length - 1, 1),
          height - PAD - ((d - min) / range) * (height - 2 * PAD),
        ]);
        const pointsStr = pts.map((p) => p.join(",")).join(" ");
        const last = pts[pts.length - 1] as [number, number];
        const first = pts[0] as [number, number];
        const areaD =
          series.length === 1
            ? `M${first[0]},${height - PAD} L${pointsStr.split(" ").join(" L")} L${last[0]},${height - PAD} Z`
            : null;
        return (
          <Fragment key={si}>
            {areaD && <Path d={areaD} fill={s.color} opacity={0.12} />}
            <Polyline
              points={pointsStr}
              fill="none"
              stroke={s.color}
              strokeWidth={2.5}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <Circle cx={last[0]} cy={last[1]} r={4} fill={s.color} />
          </Fragment>
        );
      })}
    </Svg>
  );
}
