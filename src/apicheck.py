"""Lightweight REST API contract & latency SLO verifier (zero external dependencies)."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List

TYPE_MAP = {
    "str": str,
    "int": int,
    "float": (int, float),
    "bool": bool,
    "list": list,
    "dict": dict,
}


def validate_schema(payload: Any, schema: Dict[str, str]) -> List[str]:
    if not isinstance(payload, dict):
        return ["Response JSON must be an object"]
    errors: List[str] = []
    for field, type_name in schema.items():
        if field not in payload:
            errors.append(f"Missing required field '{field}'")
            continue
        expected = TYPE_MAP.get(type_name)
        val = payload[field]
        if expected is int and isinstance(val, bool):
            errors.append(f"Field '{field}' expected int, got bool")
        elif expected and not isinstance(val, expected):
            errors.append(f"Field '{field}' expected {type_name}, got {type(val).__name__}")
    return errors


def check_contract(base_url: str, spec: Dict[str, Any], timeout: float = 5.0) -> Dict[str, Any]:
    url = base_url.rstrip("/") + spec["path"]
    method = spec.get("method", "GET").upper()
    data = json.dumps(spec["body"]).encode("utf-8") if "body" in spec else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})

    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        status = err.code
        raw = err.read().decode("utf-8", errors="replace")
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    errors: List[str] = []
    if status != spec.get("expect_status", 200):
        errors.append(f"Expected HTTP {spec.get('expect_status', 200)}, got {status}")
    max_ms = spec.get("max_latency_ms")
    if max_ms is not None and latency_ms > max_ms:
        errors.append(f"Latency {latency_ms}ms exceeded SLO {max_ms}ms")
    if "expect_schema" in spec:
        try:
            body = json.loads(raw)
            errors.extend(validate_schema(body, spec["expect_schema"]))
        except Exception:
            errors.append("Response body is not valid JSON")
    return {"path": spec["path"], "status": status, "latency_ms": latency_ms, "passed": len(errors) == 0, "errors": errors}
