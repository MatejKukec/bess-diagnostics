"""Authored scenario data.

Two authoring paths, per the diagnostics-engine-v2 design
(`docs/day1b-diagnostics-engine-design.md`):

- **M1, M2, M3, M5, M6, M7, M8** — authored as `GroundTruthTargets`, a
  physical state (SOH, resistance, cell imbalance, pack temp) that
  `registers.py` samples noisy registers from, which `algorithms/` then runs
  real estimators over. The method's displayed value is whatever the
  algorithm actually computes — not authored directly.
- **M4, M9** — authored the original (Day 1) way: a target value that the
  engine random-walks around each tick. Their real inputs (ambient temp,
  solar irradiance) are hardware-gated even on the real system, so there's
  nothing to derive them from; see the design doc §1.

`initial_damage_fraction` seeds M6's rainflow/Miner's tracker with a
"prior-life" cycle-damage baseline (same idea as `CoulombCounter`'s
`initial_capacity_ah` — a commissioning-time prior, not a guess from nothing).
"""

from dataclasses import dataclass, field

from .registers import GroundTruthTargets


@dataclass(frozen=True)
class MethodMeta:
    """Static per-method content: display text + how to format/perturb its value."""

    id: str
    short: str
    label: str
    range_label: str
    ok_message: str
    watch_message: str
    ok_action: str
    watch_action: str
    unit_fmt: str  # e.g. "{:.0f}%" — applied to value * scale
    scale: float = 1.0
    noise_std: float = 0.1  # tick-to-tick random-walk noise, in raw value units (M4/M9 only)
    floor: float = 0.0
    ceiling: float | None = None

    def format(self, value: float) -> str:
        return self.unit_fmt.format(value * self.scale)


@dataclass(frozen=True)
class ScenarioSpec:
    id: str
    name: str
    description: str
    ground_truth: GroundTruthTargets  # -> registers.py -> algorithms/ (7 methods)
    initial_damage_fraction: float  # M6 prior-life baseline
    legacy_targets: dict[str, float]  # M4/M9 resting values, raw units (pre-scale)
    authored_watch: frozenset[str] = field(default_factory=frozenset)  # M4/M9 only — others are algorithm-derived
    fault_level: bool = False  # escalates the health-score cap from 85 to 60


METHOD_META: dict[str, MethodMeta] = {
    "m1": MethodMeta(
        id="m1",
        short="Cell Health",
        label="Battery Cell Health",
        range_label="Healthy: above 80%",
        ok_message="Your battery cells are holding their charge capacity well.",
        watch_message="Cell health has dropped and is approaching the point where performance starts to fade.",
        ok_action="No action needed.",
        watch_action="Schedule a checkup with your installer within the next few weeks.",
        unit_fmt="{:.0f}%",
        noise_std=0.15,
        floor=50.0,
        ceiling=100.0,
    ),
    "m2": MethodMeta(
        id="m2",
        short="Capacity",
        label="Usable Capacity",
        range_label="Healthy: less than 10% capacity fade",
        ok_message="Your battery still stores close to its original amount of usable energy.",
        watch_message="Usable capacity has faded noticeably below its original rating.",
        ok_action="No action needed.",
        watch_action="Capacity loss is accelerating — a service visit can confirm the cause.",
        unit_fmt="{:.1f}%",
        noise_std=0.05,
        floor=1.0,
        ceiling=10.0,
    ),
    "m3": MethodMeta(
        id="m3",
        short="Thermal Aging",
        label="Long-Term Heat Aging",
        range_label="Healthy: aging rate near 1.0x",
        ok_message="Operating temperatures are aging the battery at a normal rate.",
        watch_message="Elevated temperatures are aging the battery faster than normal.",
        ok_action="No action needed.",
        watch_action="Improve airflow or shading around the battery enclosure.",
        unit_fmt="{:.1f}x",
        noise_std=0.03,
        floor=0.5,
    ),
    "m4": MethodMeta(
        id="m4",
        short="Pack Temperature",
        label="Pack Temperature Margin",
        range_label="Healthy: well below the safety limit",
        ok_message="Pack temperature is comfortably within its safe operating range.",
        watch_message="Pack temperature is running hot and getting closer to its safety limit.",
        ok_action="No action needed.",
        watch_action="Check enclosure ventilation and reduce load if temperatures keep climbing.",
        unit_fmt="{:.0f}°C",
        noise_std=0.3,
        floor=15.0,
        ceiling=50.0,
    ),
    "m5": MethodMeta(
        id="m5",
        short="Internal Resistance",
        label="Internal Resistance",
        range_label="Healthy: minimal drift from baseline",
        ok_message="Internal resistance is close to its baseline — power delivery is unaffected.",
        watch_message="Internal resistance is drifting upward faster than expected.",
        ok_action="No action needed.",
        watch_action="Have a technician check connections and pack condition.",
        unit_fmt="{:.2f} mΩ",
        noise_std=0.01,
        floor=0.5,
    ),
    "m6": MethodMeta(
        id="m6",
        short="Cycle Life",
        label="Cycle Life Used",
        range_label="Healthy: well under 100% of rated cycle life",
        ok_message="Cycling has used only a modest share of the battery's rated cycle life.",
        watch_message="Cycling has used a large share of the battery's rated cycle life.",
        ok_action="No action needed.",
        watch_action="Consider a shallower charge/discharge routine to slow cycle wear.",
        unit_fmt="{:.0f}%",
        scale=100.0,  # stored as a 0-1 fraction, displayed as %
        noise_std=0.005,
        floor=0.0,
        ceiling=1.0,
    ),
    "m7": MethodMeta(
        id="m7",
        short="Remaining Life",
        label="Remaining Useful Life",
        range_label="Healthy: several years of margin remaining",
        ok_message="The battery has healthy years of service life remaining.",
        watch_message="Remaining useful life has dropped sharply and needs attention soon.",
        ok_action="No action needed.",
        watch_action="Plan a replacement conversation with your installer.",
        unit_fmt="{:.1f} yr",
        noise_std=0.05,
        floor=0.0,
    ),
    "m8": MethodMeta(
        id="m8",
        short="Cell Balance",
        label="Cell Voltage Balance",
        range_label="Healthy: under 15 mV spread between cells",
        ok_message="All cells are staying balanced within a tight voltage range.",
        watch_message="One cell is drifting out of balance from the rest of the pack.",
        ok_action="No action needed.",
        watch_action="A balancing cycle or technician check is recommended.",
        unit_fmt="{:.0f} mV",
        noise_std=1.0,
        floor=0.0,
    ),
    "m9": MethodMeta(
        id="m9",
        short="Solar Performance",
        label="Solar Performance Ratio",
        range_label="Healthy: performance ratio above 90%",
        ok_message="Solar output is tracking closely with expected performance for current conditions.",
        watch_message="Solar output is underperforming expected conditions, possibly from soiling.",
        ok_action="No action needed.",
        watch_action="Inspect panels for soiling or shading.",
        unit_fmt="{:.0f}%",
        noise_std=0.5,
        floor=50.0,
        ceiling=100.0,
    ),
}


SCENARIOS: dict[str, ScenarioSpec] = {
    "baseline": ScenarioSpec(
        id="baseline",
        name="Baseline",
        description="Everything nominal.",
        ground_truth=GroundTruthTargets(soh_pct=99.5, resistance_mohm=1.0, cell4_offset_mv=3.0, pack_temp_c=25.0),
        initial_damage_fraction=0.05,
        legacy_targets={"m4": 26.6, "m9": 97.0},
    ),
    "cell-imbalance": ScenarioSpec(
        id="cell-imbalance",
        name="Cell Imbalance",
        description="The canonical demo scenario — cell 4 drifting out of balance.",
        ground_truth=GroundTruthTargets(soh_pct=98.0, resistance_mohm=1.02, cell4_offset_mv=31.0, pack_temp_c=27.0),
        initial_damage_fraction=0.08,
        legacy_targets={"m4": 28.0, "m9": 97.0},
    ),
    "thermal-stress": ScenarioSpec(
        id="thermal-stress",
        name="Thermal Stress",
        description="Pack running hot; thermal margin and long-term aging both degraded.",
        ground_truth=GroundTruthTargets(soh_pct=94.5, resistance_mohm=1.15, cell4_offset_mv=12.0, pack_temp_c=42.5),
        initial_damage_fraction=0.15,
        legacy_targets={"m4": 42.5, "m9": 96.0},
        authored_watch=frozenset({"m4"}),
    ),
    "capacity-fade": ScenarioSpec(
        id="capacity-fade",
        name="Capacity Fade",
        description="Usable capacity heavily degraded; remaining useful life collapsing.",
        ground_truth=GroundTruthTargets(soh_pct=88.0, resistance_mohm=1.20, cell4_offset_mv=6.0, pack_temp_c=25.0),
        initial_damage_fraction=0.05,
        legacy_targets={"m4": 25.0, "m9": 97.0},
    ),
    "multi-fault": ScenarioSpec(
        id="multi-fault",
        name="Multi-Fault",
        description="Several methods flagged at once — stress-tests the alarm-fatigue discipline.",
        ground_truth=GroundTruthTargets(soh_pct=88.0, resistance_mohm=1.55, cell4_offset_mv=35.0, pack_temp_c=39.0),
        initial_damage_fraction=0.65,
        legacy_targets={"m4": 39.0, "m9": 95.0},
        authored_watch=frozenset({"m4"}),
        fault_level=True,
    ),
}
