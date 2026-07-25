"""`simulator start|stop|list|status` — spawns/controls the API as a background process.

No UI here by design (dev plan §2): start spawns uvicorn + writes a pidfile,
stop reads it and kills the process, list/status query the running instance
over its own REST API.
"""

import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, TypedDict, cast

import httpx
import typer

from .scenarios import SCENARIOS


class SimState(TypedDict):
    pid: int
    port: int
    scenario: str
    started_at: str


STATE_DIR = Path.home() / ".bess-simulator"
PID_FILE = STATE_DIR / "simulator.json"
LOG_FILE = STATE_DIR / "simulator.log"
STARTUP_TIMEOUT_S = 5.0
POLL_INTERVAL_S = 0.25

app = typer.Typer(add_completion=False, no_args_is_help=True)


def _read_state() -> SimState | None:
    if not PID_FILE.exists():
        return None
    try:
        return cast(SimState, json.loads(PID_FILE.read_text()))
    except (json.JSONDecodeError, OSError):
        return None


def _write_state(pid: int, port: int, scenario: str) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state: SimState = {
        "pid": pid,
        "port": port,
        "scenario": scenario,
        "started_at": datetime.now(timezone.utc).isoformat(),
    }
    PID_FILE.write_text(json.dumps(state))


def _pid_alive(pid: int) -> bool:
    """Cross-platform liveness check — os.kill(pid, 0) is not reliable on Windows."""
    if sys.platform == "win32":
        result = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True, check=False)
        return str(pid) in result.stdout
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # exists, just owned by someone else
    return True


@app.command()
def start(
    scenario: Annotated[str, typer.Option(help="Scenario id to start with.")] = "baseline",
    port: Annotated[int, typer.Option(help="Port to bind the REST/WS API to.")] = 8080,
    tick_seconds: Annotated[float, typer.Option(help="Seconds between WS ticks.")] = 4.0,
) -> None:
    """Start the simulator as a background process."""
    if scenario not in SCENARIOS:
        typer.echo(f"Unknown scenario '{scenario}'. Choices: {', '.join(SCENARIOS)}", err=True)
        raise typer.Exit(1)

    state = _read_state()
    if state and _pid_alive(state["pid"]):
        typer.echo(f"Already running (pid {state['pid']}, port {state['port']}). Run 'simulator stop' first.")
        raise typer.Exit(1)

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["BESS_SCENARIO"] = scenario
    env["BESS_TICK_SECONDS"] = str(tick_seconds)
    cmd = [sys.executable, "-m", "uvicorn", "bess_simulator.api:app", "--host", "127.0.0.1", "--port", str(port)]

    with open(LOG_FILE, "ab") as log_fh:
        if sys.platform == "win32":
            flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
            proc = subprocess.Popen(  # noqa: S603
                cmd, env=env, creationflags=flags, stdout=log_fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL
            )
        else:
            proc = subprocess.Popen(  # noqa: S603
                cmd, env=env, start_new_session=True, stdout=log_fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL
            )

    _write_state(proc.pid, port, scenario)

    deadline = time.monotonic() + STARTUP_TIMEOUT_S
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"http://127.0.0.1:{port}/api/status", timeout=0.5)
            if r.status_code == 200:
                typer.echo(f"Started (pid {proc.pid}) — scenario '{scenario}' on http://127.0.0.1:{port}")
                return
        except httpx.HTTPError:
            pass
        time.sleep(POLL_INTERVAL_S)

    typer.echo(f"Simulator didn't respond within {STARTUP_TIMEOUT_S:.0f}s — check {LOG_FILE}", err=True)
    raise typer.Exit(1)


@app.command()
def stop() -> None:
    """Stop the background simulator process."""
    state = _read_state()
    if not state:
        typer.echo("Not running.")
        return
    pid = state["pid"]
    if not _pid_alive(pid):
        typer.echo("Not running (stale pidfile removed).")
        PID_FILE.unlink(missing_ok=True)
        return

    os.kill(pid, signal.SIGTERM)
    for _ in range(20):
        if not _pid_alive(pid):
            break
        time.sleep(POLL_INTERVAL_S)
    else:
        if sys.platform != "win32":
            os.kill(pid, signal.SIGKILL)

    PID_FILE.unlink(missing_ok=True)
    typer.echo(f"Stopped (pid {pid}).")


@app.command(name="list")
def list_scenarios() -> None:
    """List available scenarios by querying the running instance."""
    state = _read_state()
    if not state or not _pid_alive(state["pid"]):
        typer.echo("Not running. Start it first with 'simulator start'.", err=True)
        raise typer.Exit(1)
    r = httpx.get(f"http://127.0.0.1:{state['port']}/api/scenarios", timeout=2.0)
    r.raise_for_status()
    for s in r.json():
        typer.echo(f"{s['id']:<16} {s['name']:<16} {s['description']}")


@app.command()
def status() -> None:
    """Show status of the running instance."""
    state = _read_state()
    if not state or not _pid_alive(state["pid"]):
        typer.echo("Not running.")
        return
    r = httpx.get(f"http://127.0.0.1:{state['port']}/api/status", timeout=2.0)
    r.raise_for_status()
    body = r.json()
    typer.echo(
        f"running={body['running']} scenario={body['scenario']} "
        f"uptime_s={body['uptime_s']:.0f} port={state['port']} pid={state['pid']}"
    )


if __name__ == "__main__":
    app()
