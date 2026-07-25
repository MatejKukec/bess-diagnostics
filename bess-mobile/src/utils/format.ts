export interface Band {
  label: string;
  colorKey: "success" | "warning" | "danger";
}

// Ported from HomeApp.jsx bandFor() — thresholds match FINAL spec §3.2.
export function bandFor(score: number): Band {
  if (score >= 90) return { label: "Excellent", colorKey: "success" };
  if (score >= 70) return { label: "Good", colorKey: "success" };
  if (score >= 50) return { label: "Watch", colorKey: "warning" };
  return { label: "Fault", colorKey: "danger" };
}

export function formatRuntime(minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  return h > 0 ? `${h}h ${m}m` : `${m}m`;
}

export function formatPowerFlow(watts: number): string {
  const rounded = Math.round(watts);
  const sign = rounded > 0 ? "+" : "";
  return `${sign}${rounded}W`;
}

export function formatSoc(soc: number): string {
  return `${soc.toFixed(0)}%`;
}

export function formatPackTemp(celsius: number): string {
  return `${celsius.toFixed(1)}°C`;
}

export function issueLabel(count: number): string {
  if (count === 0) return "All systems normal";
  return count === 1 ? "1 issue needs attention" : `${count} issues need attention`;
}
