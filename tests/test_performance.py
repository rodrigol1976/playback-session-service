"""Latency and startup budgets from slo.json.

The service runs behind an autoscaler that adds instances during live
events; slow startup means dropped sessions at kickoff. Budgets are measured
on a developer laptop; numbers are medians/percentiles over several runs to
keep the check stable. Run them on an otherwise idle machine; the failure
message reports the load average.
"""

import os
import statistics
import subprocess
import sys
import time

import pytest

from tests.conftest import ROOT, load_json, valid_request

pytestmark = pytest.mark.perf

SLO = load_json(ROOT / "slo.json")
STARTUP_RUNS = 9
LATENCY_REQUESTS = 400
WARMUP_REQUESTS = 50


def p95(samples):
    return statistics.quantiles(samples, n=100)[94]


def measure_startup_ms():
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    start = time.perf_counter()
    with subprocess.Popen(
        [sys.executable, "-m", "playback_session", "--port", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
        cwd=ROOT,
    ) as proc:
        line = proc.stdout.readline()
        elapsed = (time.perf_counter() - start) * 1000
        proc.terminate()
        _, stderr = proc.communicate(timeout=5)
    assert line.startswith("ready "), stderr
    return elapsed


def measure_bare_interpreter_ms():
    start = time.perf_counter()
    subprocess.run([sys.executable, "-c", "pass"], check=True)
    return (time.perf_counter() - start) * 1000


def test_startup_time_within_budget():
    # Budget is the service's own cost: time to "ready" minus a bare interpreter
    # start, sampled interleaved so machine load affects both sides alike.
    overheads = []
    for _ in range(STARTUP_RUNS):
        bare = measure_bare_interpreter_ms()
        overheads.append(measure_startup_ms() - bare)
    median = statistics.median(overheads)
    print(f"\n[perf] startup overhead p50 = {median:.0f} ms (budget {SLO['startup_overhead_ms_p50']})")
    assert median <= SLO["startup_overhead_ms_p50"], (
        f"startup overhead p50 {median:.0f} ms, samples {sorted(round(o) for o in overheads)}, "
        f"loadavg {os.getloadavg()[0]:.1f}"
    )


def test_create_session_latency_within_budget(client):
    for _ in range(WARMUP_REQUESTS):
        client.request("POST", "/v1/sessions", valid_request())
    samples = []
    for i in range(LATENCY_REQUESTS):
        body = valid_request(start_position_s=i, bitrate_cap_kbps=4000 + i)
        t = time.perf_counter()
        status, _ = client.request("POST", "/v1/sessions", body)
        samples.append((time.perf_counter() - t) * 1000)
        assert status == 201
    print(f"\n[perf] create p95 = {p95(samples):.2f} ms (budget {SLO['create_session_latency_ms_p95']})")
    assert p95(samples) <= SLO["create_session_latency_ms_p95"], f"create p95 {p95(samples):.2f} ms"


def test_get_session_latency_within_budget(client):
    ids = [client.request("POST", "/v1/sessions", valid_request())[1]["session_id"] for _ in range(50)]
    samples = []
    for i in range(LATENCY_REQUESTS):
        t = time.perf_counter()
        status, _ = client.request("GET", f"/v1/sessions/{ids[i % len(ids)]}")
        samples.append((time.perf_counter() - t) * 1000)
        assert status == 200
    print(f"\n[perf] get p95 = {p95(samples):.2f} ms (budget {SLO['get_session_latency_ms_p95']})")
    assert p95(samples) <= SLO["get_session_latency_ms_p95"], f"get p95 {p95(samples):.2f} ms"
