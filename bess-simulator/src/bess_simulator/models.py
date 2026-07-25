from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    """Base for wire models — snake_case fields, camelCase on the wire.

    Keeps the mobile app's exact JSON shape (e.g. `rangeLabel`, `methodsLive`)
    without renaming Python fields away from PEP 8.
    """

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Method(CamelModel):
    """One diagnostic method tile — exact shape of the mobile app's `METHODS` array."""

    id: str
    watch: bool
    short: str
    label: str
    value: str
    range_label: str
    message: str
    trend: str  # "up" | "down" | "flat"
    action: str


class MethodTick(CamelModel):
    """Reduced per-method payload pushed on every WS tick (bandwidth, not detail)."""

    id: str
    value: str
    watch: bool


class HealthScore(CamelModel):
    score: int
    methods_live: int
    capped: bool
    updated_at: datetime


class HomeStats(CamelModel):
    soc: float
    power_flow_w: float
    pack_temp_c: float
    runtime_min: float


class Scenario(BaseModel):
    id: str
    name: str
    description: str


class StatusResponse(BaseModel):
    running: bool
    scenario: str
    uptime_s: float


class HistoryPoint(BaseModel):
    t: datetime
    v: float


class MethodHistory(BaseModel):
    id: str
    points: list[HistoryPoint]


class RegisterSnapshot(CamelModel):
    """Current raw register values — the simulated Victron register reads."""

    v: float
    i: float
    t: float
    soc: float
    cell_v: list[float]
    charge_cycles: float
    charged_energy_wh: float
    discharged_energy_wh: float
    nameplate_ah: float
    updated_at: datetime


class RegisterTick(CamelModel):
    """Reduced register payload pushed on every WS tick."""

    v: float
    i: float
    t: float
    soc: float
    cell_v: list[float]


class RegisterHistory(BaseModel):
    """Bundled time series for the core scalar registers (v, i, t, soc)."""

    v: list[HistoryPoint]
    i: list[HistoryPoint]
    t: list[HistoryPoint]
    soc: list[HistoryPoint]


class AskRequest(BaseModel):
    question: Annotated[str, Field(min_length=1, max_length=500)]


class AskResponse(BaseModel):
    answer: str
    citations: list[str]


class TickMessage(CamelModel):
    type: str = "tick"
    health_score: int
    home_stats: HomeStats
    methods: list[MethodTick]
    registers: RegisterTick
    ts: datetime
