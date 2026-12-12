import argparse
import getpass
import hashlib
import json
import math
import os
from pathlib import Path

import httpx


def summaries(evidence: dict) -> list[dict]:
    rows = evidence["rows"]
    criteria = evidence["criteria"]
    expected = {"sequential": criteria["sequential_samples"], "paired": 2 * criteria["paired_rounds"]}
    result = []
    for scenario, size in expected.items():
        cases = [row for row in rows if row["scenario"] == scenario]
        samples = {case["sample"] for case in cases}
        if size < 1 or len(cases) != size or samples != set(range(1, size + 1)):
            raise ValueError(f"{scenario}: muestra incompleta o inválida")
        for case in cases:
            if not isinstance(case["ok"], bool) or type(case["wall_ms"]) is not int or case["wall_ms"] < 0:
                raise ValueError(f"{scenario}: estado o tiempo inválido")
            if case["ok"] and case["release"] != criteria["expected_release"]:
                raise ValueError(f"{scenario}: versión incoherente")
        times = sorted(case["wall_ms"] for case in cases)
        result.append({
            "scenario": scenario,
            "release": criteria["expected_release"],
            "total": size,
            "valid": sum(case["ok"] for case in cases),
            "p95_ms": times[math.ceil(size * 0.95) - 1],
            "limit_ms": criteria["p95_limit_ms"],
        })
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Registrar los agregados de una prueba de salud en la API local")
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--item-id", type=int, required=True)
    parser.add_argument("--port", type=int, default=18742)
    parser.add_argument("--username", default="evaluador")
    args = parser.parse_args()
    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    canonical = json.dumps(evidence, sort_keys=True, separators=(",", ":")).encode()
    results = summaries(evidence)
    with httpx.Client(base_url=f"http://127.0.0.1:{args.port}", timeout=15, trust_env=False) as client:
        password = os.environ.get("CHECKS_IMPORT_PASSWORD") or getpass.getpass()
        token = client.post("/token", data={"username": args.username, "password": password})
        token.raise_for_status()
        client.headers["Authorization"] = f"Bearer {token.json()['access_token']}"
        for result in results:
            key = hashlib.sha256(canonical + f"|{args.item_id}|{result['scenario']}".encode()).hexdigest()
            response = client.post("/runs/", json={"item_id": args.item_id, "source_key": key, **result})
            response.raise_for_status()
            saved = response.json()
            print(json.dumps({"id": saved["id"], "scenario": saved["scenario"], "passed": saved["passed"]}))


if __name__ == "__main__":
    main()
