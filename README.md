# ResolveAI — Technical Support Investigation Agent

Investigate a synthetic webhook failure using incident logs, an OpenAPI
contract, and reproducible simulator requests. Generate a repair proposal
with Gemini, validate its boundaries, and test it before reporting success.

## Current capabilities

- React/TypeScript investigation dashboard.
- FastAPI investigation endpoints.
- Deterministic baseline and optional Gemini-assisted diagnosis.
- Structured proposals validated with Pydantic.
- Field renaming without changing the original values.
- Simulator verification and escalation when a repair cannot be verified.
- Evidence records, execution history, and reported token usage.
- Offline tests and GitHub Actions checks.

## Example workflow

The incident payload contains `orderId`, while the customer simulator
requires `order_id`.

ResolveAI reads the logs, inspects the contract, and reproduces HTTP 422.
In Gemini mode, the model proposes a field rename. Application code
validates the proposal and constructs the candidate payload. The simulator
must accept it and return matching values before the investigation is
marked `verified_in_simulator`.

No production change is applied.

## Local setup

Requires Python 3.12 and Node.js 24.

From the repository root:

    python3.12 -m venv .venv
    ./.venv/bin/python -m pip install -r requirements.txt
    npm --prefix apps/web ci

### Terminal 1 — API

    ./.venv/bin/python -m uvicorn services.api.app.main:app --host 127.0.0.1 --port 8030

Leave this terminal running.

### Terminal 2 — Frontend

    cd apps/web
    npm run dev

Open http://127.0.0.1:5174.
API documentation: http://127.0.0.1:8030/docs.

The Vite development server proxies `/api` requests to FastAPI.
The frontend production build alone does not configure a deployment proxy.

## Optional Gemini configuration

From the repository root:

    ./.venv/bin/python scripts/configure_gemini.py

Enter your API key privately and an accessible model ID.
The demonstrated model is `gemini-3.5-flash-lite`; availability and quotas
depend on the provider and account.

The key is stored in the ignored root `.env`, never in frontend code.
Do not commit that file.

Choose Gemini in the dashboard to make a live investigation request.
This sends synthetic evidence to Google and consumes API quota.

The dashboard defaults to deterministic mode. The API exposes separate
endpoints; `RESOLVEAI_MODE` is not currently an API enable/disable gate.

## Endpoints

- `GET /health`
- `POST /investigations` — deterministic baseline
- `POST /investigations/ai` — Gemini-assisted proposal

Both investigation endpoints accept:

    {"customer_id": "demo-logistics"}

## Checks

From the repository root:

    ./.venv/bin/python -m pytest -q
    npm --prefix apps/web run build

Model responses are mocked in automated tests. CI needs no Gemini key
and makes no live generation requests.

## Scope and limitations

This is an early local prototype using one synthetic incident and a fixed,
in-process customer simulator.

The supported repair is a single top-level field rename. This is not a
general-purpose code repair or autonomous deployment system.

Simulator success does not establish production correctness. Model
explanations require human judgment.

Authentication, production tenant isolation, approvals for external
system changes, documentation retrieval, and container deployment
are not implemented yet. Scenario evaluation covers five synthetic
development cases.

The local demo must not be exposed publicly as-is. Reported token usage
is not complete billing or dollar-cost accounting.

## Scenario evaluation

Run the offline baseline:

    ./.venv/bin/python evals/evaluate.py --mode deterministic

Optional live Gemini evaluation consumes API quota:

    ./.venv/bin/python evals/evaluate.py --mode gemini

Reports are saved under the ignored `storage/evaluations/` directory.

On December 23, 2026, both modes passed all five synthetic development
cases: repairable field name, invalid status, already-valid request,
conflicting order identifiers, and missing logs.

Checks cover expected outcomes, the corrected payload where applicable,
the successful verification trajectory, and independent simulator replay.
Provider failures remain failures on a case that requires a verified repair.

These are development cases, not a held-out benchmark. The evaluation
does not establish explanation quality, general diagnostic accuracy,
prompt-injection robustness, or production reliability.

CI runs only the deterministic evaluation and offline tests.

## Saved history and approved exports

Investigations are stored locally in `storage/resolveai.sqlite3`.
Reopening a saved result reads the stored evidence without calling Gemini.

Verified investigations can be exported after explicit confirmation and
entry of a reviewer label. The saved approval snapshot includes the
investigation ID, approval time, reviewer label, proposed payload, and
supporting evidence.

Repeated approval returns the original export snapshot. Escalated
investigations cannot be exported through this approval workflow.

Approval authorizes exporting a proposal only. No production repair is
applied. Reviewer labels are self-reported and are not authenticated.

History and approvals are local SQLite records, not a tamper-proof audit
system. Keep this unauthenticated demo bound to localhost.

Additional endpoints:

- `GET /history`
- `GET /history/{investigation_id}`
- `POST /history/{investigation_id}/approve-export`

## Run with Docker

Requires Docker Desktop with its engine running.

### Deterministic demo

No Gemini key is required:

```bash
docker compose -p resolveai-demo -f compose.yaml up -d --build --wait
```

Open http://localhost:5175. Select Deterministic mode and investigate
the synthetic delivery incident.

### Gemini investigations

Configure your local `.env` first:

```bash
python scripts/configure_gemini.py
```

Then start with the Gemini override:

```bash
docker compose -p resolveai-demo   -f compose.yaml -f compose.gemini.yaml   up -d --build --wait
```

Select Gemini in the interface. Investigations send synthetic evidence
to Gemini and consume API quota. Credentials are supplied to the API
container at runtime; `.env` is excluded from Docker builds and Git.

### Persistent history

SQLite history and approved exports are stored in the
`investigation-data` named volume. They survive container replacement.
Docker history is separate from the local Python application's history.

Stop the stack while preserving its data:

```bash
docker compose -p resolveai-demo -f compose.yaml down
```

Adding `--volumes` deletes the stack's saved data.

### Integration check

With the stack running:

```bash
python scripts/smoke_stack.py
```

The check verifies frontend HTML, API proxying, a deterministic
investigation, saved evidence, and repeatable approved exports.
It saves one synthetic investigation and makes no Gemini requests.

The Docker integration GitHub Actions workflow builds and checks the
stack without Gemini credentials. The HTML check does not replace
browser interaction testing.

This remains a local, unauthenticated demo using synthetic incidents.
Approval authorizes exporting a proposal; it does not deploy a fix.

## Screenshots

### Gemini investigation and verification

![Gemini investigation with explanation and tool results](docs/images/investigation.png)

### Human approval for proposal export

![Recorded approval to export a proposal without applying a production change](docs/images/approved_export.png)
