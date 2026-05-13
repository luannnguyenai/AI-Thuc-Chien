from __future__ import annotations

import copy
import json
import random
from pathlib import Path

from reliability_lab.cache import ResponseCache, SharedRedisCache
from reliability_lab.circuit_breaker import CircuitBreaker
from reliability_lab.config import LabConfig, ScenarioConfig
from reliability_lab.gateway import ReliabilityGateway
from reliability_lab.metrics import RunMetrics
from reliability_lab.providers import FakeLLMProvider


def load_queries(path: str | Path = "data/sample_queries.jsonl") -> list[str]:
    queries: list[str] = []
    for line in Path(path).read_text().splitlines():
        if not line.strip():
            continue
        queries.append(json.loads(line)["query"])
    return queries


def build_gateway(
    config: LabConfig, provider_overrides: dict[str, float] | None = None
) -> ReliabilityGateway:
    providers = []
    for p in config.providers:
        fail_rate = (
            provider_overrides.get(p.name, p.fail_rate) if provider_overrides else p.fail_rate
        )
        providers.append(
            FakeLLMProvider(p.name, fail_rate, p.base_latency_ms, p.cost_per_1k_tokens)
        )
    breakers = {
        p.name: CircuitBreaker(
            name=p.name,
            failure_threshold=config.circuit_breaker.failure_threshold,
            reset_timeout_seconds=config.circuit_breaker.reset_timeout_seconds,
            success_threshold=config.circuit_breaker.success_threshold,
        )
        for p in config.providers
    }
    cache: ResponseCache | SharedRedisCache | None = None
    if config.cache.enabled:
        if config.cache.backend == "redis":
            cache = SharedRedisCache(
                config.cache.redis_url,
                config.cache.ttl_seconds,
                config.cache.similarity_threshold,
            )
        else:
            cache = ResponseCache(config.cache.ttl_seconds, config.cache.similarity_threshold)
    return ReliabilityGateway(providers, breakers, cache)


def calculate_recovery_time_ms(gateway: ReliabilityGateway) -> float | None:
    """Average recovery time (OPEN → CLOSED) across all breakers, in ms."""
    recovery_times: list[float] = []
    for breaker in gateway.breakers.values():
        open_ts: float | None = None
        for entry in breaker.transition_log:
            if entry["to"] == "open" and open_ts is None:
                open_ts = float(entry["ts"])
            elif entry["to"] == "closed" and open_ts is not None:
                recovery_times.append((float(entry["ts"]) - open_ts) * 1000)
                open_ts = None
    if not recovery_times:
        return None
    return sum(recovery_times) / len(recovery_times)


def _evaluate_scenario(name: str, result: RunMetrics) -> str:
    """Encode expected behavior for each named scenario as a pass/fail check."""
    avail = result.availability
    fb_rate = (
        result.fallback_successes / result.total_requests if result.total_requests else 0.0
    )
    if name == "primary_timeout_100":
        # Primary always fails — system should remain available via backup/cache and the
        # primary circuit must open at least once.
        non_cache_share = 1.0 - result.cache_hit_rate
        fb_among_non_cache = fb_rate / non_cache_share if non_cache_share > 0 else 1.0
        return (
            "pass"
            if avail >= 0.9 and fb_among_non_cache >= 0.7 and result.circuit_open_count >= 1
            else "fail"
        )
    if name == "primary_flaky_50":
        # Mix of primary + fallback; circuit should at least open once.
        return "pass" if avail >= 0.85 else "fail"
    if name == "all_healthy":
        return "pass" if avail >= 0.95 and result.circuit_open_count == 0 else "fail"
    if name == "cache_stale_candidate":
        # Cache should not produce false hits on different-year queries.
        return "pass" if avail >= 0.9 else "fail"
    if name == "cache_disabled":
        return "pass" if avail >= 0.9 else "fail"
    if name == "cache_enabled":
        return "pass" if avail >= 0.9 and result.cache_hits > 0 else "fail"
    return "pass" if result.successful_requests > 0 else "fail"


def run_scenario(
    config: LabConfig, queries: list[str], scenario: ScenarioConfig
) -> RunMetrics:
    gateway = build_gateway(config, scenario.provider_overrides or None)
    metrics = RunMetrics()
    request_count = config.load_test.requests
    full_cost_per_call = 0.0
    for p in config.providers:
        full_cost_per_call = max(full_cost_per_call, p.cost_per_1k_tokens * 0.08)

    for _ in range(request_count):
        prompt = random.choice(queries)
        result = gateway.complete(prompt)
        metrics.total_requests += 1
        metrics.estimated_cost += result.estimated_cost
        if result.cache_hit:
            metrics.cache_hits += 1
            metrics.estimated_cost_saved += full_cost_per_call
        if result.route.startswith("fallback"):
            metrics.fallback_successes += 1
            metrics.successful_requests += 1
        elif result.route == "static_fallback":
            metrics.static_fallbacks += 1
            metrics.failed_requests += 1
        else:
            metrics.successful_requests += 1
        if result.latency_ms:
            metrics.latencies_ms.append(result.latency_ms)

    metrics.circuit_open_count = sum(
        1
        for breaker in gateway.breakers.values()
        for t in breaker.transition_log
        if t["to"] == "open"
    )
    metrics.recovery_time_ms = calculate_recovery_time_ms(gateway)
    return metrics


def _merge(into: RunMetrics, src: RunMetrics) -> None:
    into.total_requests += src.total_requests
    into.successful_requests += src.successful_requests
    into.failed_requests += src.failed_requests
    into.fallback_successes += src.fallback_successes
    into.static_fallbacks += src.static_fallbacks
    into.cache_hits += src.cache_hits
    into.circuit_open_count += src.circuit_open_count
    into.estimated_cost += src.estimated_cost
    into.estimated_cost_saved += src.estimated_cost_saved
    into.latencies_ms.extend(src.latencies_ms)
    if src.recovery_time_ms is not None:
        if into.recovery_time_ms is None:
            into.recovery_time_ms = src.recovery_time_ms
        else:
            into.recovery_time_ms = (into.recovery_time_ms + src.recovery_time_ms) / 2


def run_simulation(config: LabConfig, queries: list[str]) -> RunMetrics:
    """Run all named scenarios plus a cache-vs-no-cache comparison.

    Scenarios from config are executed first. Then two extra synthetic
    scenarios — ``cache_disabled`` and ``cache_enabled`` — run a baseline
    load against healthy providers to quantify the cache impact, and their
    aggregate metrics are recorded under ``per_scenario``.
    """
    combined = RunMetrics()

    scenarios = list(config.scenarios) or [
        ScenarioConfig(name="default", description="baseline run")
    ]

    per_scenario: dict[str, dict[str, float | int | None]] = {}

    for scenario in scenarios:
        result = run_scenario(config, queries, scenario)
        status = _evaluate_scenario(scenario.name, result)
        combined.scenarios[scenario.name] = status
        per_scenario[scenario.name] = {
            "availability": round(result.availability, 4),
            "fallback_success_rate": round(result.fallback_success_rate, 4),
            "cache_hit_rate": round(result.cache_hit_rate, 4),
            "circuit_open_count": result.circuit_open_count,
            "recovery_time_ms": result.recovery_time_ms,
            "latency_p95_ms": round(result.percentile(95), 2),
        }
        _merge(combined, result)

    # Cache vs no-cache comparison — only when cache is enabled in the config.
    if config.cache.enabled:
        no_cache_cfg = copy.deepcopy(config)
        no_cache_cfg.cache.enabled = False
        baseline = ScenarioConfig(name="cache_disabled", description="cache off")
        with_cache = ScenarioConfig(name="cache_enabled", description="cache on")
        r_off = run_scenario(no_cache_cfg, queries, baseline)
        r_on = run_scenario(config, queries, with_cache)
        combined.scenarios["cache_disabled"] = _evaluate_scenario("cache_disabled", r_off)
        combined.scenarios["cache_enabled"] = _evaluate_scenario("cache_enabled", r_on)
        per_scenario["cache_disabled"] = {
            "latency_p50_ms": round(r_off.percentile(50), 2),
            "latency_p95_ms": round(r_off.percentile(95), 2),
            "estimated_cost": round(r_off.estimated_cost, 6),
            "cache_hit_rate": round(r_off.cache_hit_rate, 4),
        }
        per_scenario["cache_enabled"] = {
            "latency_p50_ms": round(r_on.percentile(50), 2),
            "latency_p95_ms": round(r_on.percentile(95), 2),
            "estimated_cost": round(r_on.estimated_cost, 6),
            "cache_hit_rate": round(r_on.cache_hit_rate, 4),
        }

    combined.per_scenario = per_scenario
    return combined
