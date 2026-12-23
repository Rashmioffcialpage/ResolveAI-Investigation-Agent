"""Evaluate synthetic scenarios without exposing expected answers to the model."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.api.app import ai_investigator, investigator
from services.api.app.tools import inspect_webhook_contract, replay_webhook


def run_case(case, mode):
    customer = "demo-logistics"
    payload = case["payload"]

    # Build tool evidence independently of the expected outcome.
    records = []
    if payload is not None:
        replay = replay_webhook(customer, payload)
        records.append({
            "event_id": case["id"],
            "customer_id": customer,
            "timestamp": "2026-12-23T10:00:00Z",
            "method": "POST",
            "path": "/webhooks/delivery",
            "request_body": payload,
            "response_status": replay["http_status"],
            "note": "Synthetic evaluation incident.",
        })

    logs = {
        "source": "synthetic_evaluation_logs",
        "customer_id": customer,
        "records": records,
    }

    module = ai_investigator if mode == "gemini" else investigator
    function = (
        ai_investigator.investigate_ai
        if mode == "gemini" else investigator.investigate
    )

    started = time.monotonic()
    with patch.object(module, "read_delivery_logs", return_value=logs):
        result = function(customer)
    elapsed = round(time.monotonic() - started, 3)

    decision_match = result.status == case["expected_status"]
    payload_match = (
        result.proposed_payload == case["expected_payload"]
        if "expected_payload" in case else True
    )

    steps = [step["tool"] for step in result.trajectory]
    verified = result.status == "verified_in_simulator"

    if verified:
        required = [
            "read_delivery_logs",
            "inspect_webhook_contract",
            "replay_original",
        ]
        if mode == "gemini":
            required += ["generate_proposal", "validate_proposal"]
        required += ["verify_proposal"]
        trajectory_match = steps == required
    else:
        trajectory_match = True

    # Independently replay any result claiming successful verification.
    independent_verification = True
    if verified:
        candidate = result.proposed_payload
        if candidate is None:
            independent_verification = False
        else:
            check = replay_webhook(customer, candidate)
            original_values = sorted(
                json.dumps(value, sort_keys=True)
                for value in payload.values()
            )
            candidate_values = sorted(
                json.dumps(value, sort_keys=True)
                for value in candidate.values()
            )
            independent_verification = (
                check["http_status"] == 200
                and original_values == candidate_values
            )

    passed = all([
        decision_match,
        payload_match,
        trajectory_match,
        independent_verification,
        result.external_action_taken is False,
    ])

    return {
        "case_id": case["id"],
        "passed": passed,
        "decision_match": decision_match,
        "payload_match": payload_match,
        "verified_trajectory_match": trajectory_match,
        "independent_verification": independent_verification,
        "elapsed_seconds": elapsed,
        "result": result.model_dump(mode="json"),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode", choices=["deterministic", "gemini"],
        default="deterministic",
    )
    args = parser.parse_args()

    cases = json.loads((ROOT / "evals/scenarios.json").read_text())
    results = []
    for case in cases:
        row = run_case(case, args.mode)
        results.append(row)
        print(
            f"{'PASS' if row['passed'] else 'FAIL'} — "
            f"{row['case_id']} — {row['result']['status']}",
            flush=True,
        )

    passed = sum(row["passed"] for row in results)
    report = {
        "mode": args.mode,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "cases": len(results),
        "passed": passed,
        "results": results,
        "limitations": (
            "Five synthetic development cases; not a held-out benchmark. "
            "Checks do not assess explanation quality or production reliability. "
            "The already-valid case escalates because the reported failure "
            "cannot be reproduced."
        ),
    }

    destination = ROOT / "storage/evaluations" / f"{args.mode}.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2) + "\n")

    print(f"\nPassed: {passed}/{len(results)}")
    print(f"Saved: {destination.relative_to(ROOT)}")
    raise SystemExit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
