import pytest
from fastapi.testclient import TestClient

from bess_simulator.engine import SimulatorEngine


@pytest.fixture
def engine() -> SimulatorEngine:
    """Fresh engine, isolated from the API module's singleton."""
    return SimulatorEngine(scenario_id="baseline", tick_seconds=4.0, seed=1)


@pytest.fixture
def client() -> TestClient:
    from bess_simulator.api import app
    from bess_simulator.api import engine as api_engine

    api_engine.activate_scenario("baseline")  # reset shared state between tests
    return TestClient(app)
