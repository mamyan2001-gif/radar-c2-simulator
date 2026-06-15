"""HTTP API smoke tests for CI and portfolio verification."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from radar_c2.web.server import app

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["running"] is False
    assert body["version"] == "0.3.0"


def test_index_serves_dashboard():
    r = client.get("/")
    assert r.status_code == 200
    assert "RADAR C2" in r.text


def test_profiles_and_scenarios():
    profiles = client.get("/api/profiles").json()
    assert "dev" in profiles
    scenarios = client.get("/api/scenarios").json()
    assert isinstance(scenarios, list)
    assert len(scenarios) >= 1


def test_sim_start_stop_lifecycle():
    client.post("/api/sim/stop")
    start = client.post(
        "/api/sim/start",
        json={"profile": "dev", "scenario_file": "default.yaml", "seed": 42, "dt": 0.05},
    )
    assert start.status_code == 200
    assert start.json()["running"] is True
    assert start.json()["scenario_name"]

    stop = client.post("/api/sim/stop")
    assert stop.status_code == 200
    assert stop.json()["running"] is False


def test_config_patch():
    client.post("/api/sim/stop")
    r = client.patch(
        "/api/sim/config",
        json={"sector_start_deg": 0, "sector_end_deg": 180, "mti_enabled": True},
        headers={"X-Operator-Role": "controller"},
    )
    assert r.status_code == 200


def test_viewer_cannot_mutate():
    client.post("/api/sim/stop")
    r = client.post(
        "/api/tracks/action",
        json={"action": "drop", "track_id": 1},
        headers={"X-Operator-Role": "viewer"},
    )
    assert r.status_code == 403


def test_monte_carlo_endpoint():
    r = client.get("/api/monte-carlo?runs=2&duration=1&seed=0")
    assert r.status_code == 200
    body = r.json()
    assert body["runs"] == 2
    assert "avg_range_rmse_m" in body


def test_hil_status():
    r = client.get("/api/hil")
    assert r.status_code == 200
    body = r.json()
    assert "bridge_status" in body or "mode" in body


@pytest.mark.parametrize("path", ["/api/audit", "/api/replays", "/api/tracks/json"])
def test_read_endpoints(path):
    r = client.get(path)
    assert r.status_code == 200
