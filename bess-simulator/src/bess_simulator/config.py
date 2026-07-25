import sys

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Runtime config for the API process. Set via env vars, never hardcoded."""

    scenario: str = Field(default="baseline", alias="BESS_SCENARIO")
    tick_seconds: float = Field(default=4.0, alias="BESS_TICK_SECONDS", gt=0)
    # Optional — POST /api/ask falls back to the pattern-matched answer when unset.
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")


try:
    settings = Settings()
except ValidationError as e:
    for err in e.errors():
        print(f"  {err['loc'][0]}: {err['msg']}")
    sys.exit(1)
