def test_status_returns_running_true(client):
    r = client.get("/api/status")
    assert r.status_code == 200
    assert r.json()["running"] is True


def test_scenarios_lists_five(client):
    r = client.get("/api/scenarios")
    assert r.status_code == 200
    assert len(r.json()) == 5


def test_activate_known_scenario_switches_state(client):
    r = client.post("/api/scenario/multi-fault/activate")
    assert r.status_code == 200
    assert r.json()["id"] == "multi-fault"
    assert client.get("/api/status").json()["scenario"] == "multi-fault"


def test_activate_unknown_scenario_returns_404(client):
    r = client.post("/api/scenario/does-not-exist/activate")
    assert r.status_code == 404


def test_methods_returns_nine_methods_exact_shape(client):
    r = client.get("/api/methods")
    assert r.status_code == 200
    methods = r.json()
    assert len(methods) == 9
    expected_keys = {"id", "watch", "short", "label", "value", "rangeLabel", "message", "trend", "action"}
    assert set(methods[0].keys()) == expected_keys


def test_get_method_unknown_id_returns_404(client):
    r = client.get("/api/methods/m99")
    assert r.status_code == 404


def test_get_method_history_default_range(client):
    r = client.get("/api/methods/m1/history")
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == "m1"
    assert len(body["points"]) > 0


def test_get_method_history_invalid_range_returns_422(client):
    r = client.get("/api/methods/m1/history?range=5min")
    assert r.status_code == 422


def test_home_stats_shape(client):
    r = client.get("/api/home-stats")
    assert r.status_code == 200
    assert set(r.json().keys()) == {"soc", "powerFlowW", "packTempC", "runtimeMin"}


def test_health_score_shape(client):
    r = client.get("/api/health-score")
    assert r.status_code == 200
    assert set(r.json().keys()) == {"score", "methodsLive", "capped", "updatedAt"}


def test_registers_shape(client):
    r = client.get("/api/registers")
    assert r.status_code == 200
    body = r.json()
    expected_keys = {
        "v",
        "i",
        "t",
        "soc",
        "cellV",
        "chargeCycles",
        "chargedEnergyWh",
        "dischargedEnergyWh",
        "nameplateAh",
        "updatedAt",
    }
    assert set(body.keys()) == expected_keys
    assert len(body["cellV"]) == 4


def test_register_history_default_range(client):
    r = client.get("/api/registers/history")
    assert r.status_code == 200
    body = r.json()
    assert set(body.keys()) == {"v", "i", "t", "soc"}
    assert len(body["soc"]) > 0


def test_register_history_invalid_range_returns_422(client):
    r = client.get("/api/registers/history?range=5min")
    assert r.status_code == 422


def test_ws_live_accepts_connection(client):
    with client.websocket_connect("/ws/live"):
        pass  # connection accepted + closed cleanly; tick timing is covered by engine tests


def test_ask_returns_grounded_answer_and_citations(client):
    # No ANTHROPIC_API_KEY in the test environment -> exercises the pattern-matched
    # fallback path (see test_assistant.py for matcher-specific cases).
    r = client.post("/api/ask", json={"question": "how's the battery capacity?"})
    assert r.status_code == 200
    body = r.json()
    assert set(body.keys()) == {"answer", "citations"}
    assert body["citations"] == ["Capacity"]


def test_ask_rejects_empty_question(client):
    r = client.post("/api/ask", json={"question": ""})
    assert r.status_code == 422


def test_ask_rejects_oversized_question(client):
    r = client.post("/api/ask", json={"question": "x" * 501})
    assert r.status_code == 422
