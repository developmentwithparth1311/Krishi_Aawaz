# Krishi Awaaz

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0%2B-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?style=for-the-badge&logo=pydantic&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Bolna](https://img.shields.io/badge/Voice-Bolna-6C47FF?style=for-the-badge)
![Edesy](https://img.shields.io/badge/Intake-Edesy-0EA5E9?style=for-the-badge)
![pytest](https://img.shields.io/badge/Tests-pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)
![Ruff](https://img.shields.io/badge/Linter-Ruff-D7FF64?style=for-the-badge&logo=ruff&logoColor=black)
![Status](https://img.shields.io/badge/Status-Prototype-orange?style=for-the-badge)

**A voice-first produce selling assistant that helps farmers compare buyer offers.**

Krishi Awaaz brings farmer intake, buyer conversations, offer checks, and decision support into one workflow. A farmer shares what they want to sell and the terms that matter to them. The system can collect a confirmed listing through a voice agent, coordinate calls to configured buyers, validate the returned terms, and present a provisional result for review.

This repository contains the Python services and product prototype behind that experience: voice-provider adapters, workflow orchestration, a Bolna buyer-call service, an Edesy webhook receiver, a standalone farm-to-market decision engine, PostgreSQL persistence, and local simulation tools.

> **Prototype status:** the live Bolna flow is intended for supervised demonstrations with explicitly configured role-play buyers. Scenario data and sample prices are fictional. The standalone decision engine accepts supplied quotes and market benchmarks; it does not discover traders or fetch live mandi prices. No workflow creates a binding sale or transfers money.

## Product workflow

```mermaid
flowchart LR
    F[Farmer] --> I[Voice intake<br/>Edesy, Bolna, or Exotel]
    I -->|confirmed listing| O[Krishi Awaaz orchestration API]
    O --> V[Validate listing<br/>and apply buyer allowlist]
    V --> B[Bolna outbound buyer calls]
    B -->|execution updates and extracted terms| O
    O --> Q[Validate and rank<br/>provisional offers]
    Q --> N[PostgreSQL run record]
    Q --> T[Configured Telegram result]
    X[Standalone decision engine] -. supplied listing, quotes,<br/>routes, and benchmarks .-> D[Net return, cost and<br/>weather assessment]
```

### What each part does

| Component | Responsibility |
| --- | --- |
| **Edesy** | Collects and confirms the farmer's listing. Its separate receiver validates the webhook, stores the intake, and forwards eligible listings to the orchestration API. |
| **Bolna** | Runs configured voice agents. In the hybrid flow, the farmer intake agent hands off structured data and the backend places outbound calls to allowlisted buyers through a Bolna buyer agent. |
| **Krishi Awaaz orchestration service** | Owns validation, scenario and buyer matching, persistence, outbound call scheduling, execution recovery, quote validation, ranking, and result delivery. Bolna is the voice/call provider; the Python service coordinates the workflow and applies its backend rules. |
| **Decision engine** | Estimates net returns from supplied firm trader quotes, transport assumptions, market benchmarks, and weather data. It is a separate executable today and is **not yet called by the live Edesy → Bolna run path**. |
| **PostgreSQL** | Persists listings, runs, call state, workflow events, offers, and voice-session history. It is the supported database for persistence. |

The live orchestration service currently ranks validated buyer-call offers using its existing risk-adjusted offer logic. The decision engine is a separate decision-support module that can be run on a JSON contract; connecting that engine into the live call finalization path is a future integration step. This distinction keeps the current product description aligned with the implementation.

## End-to-end orchestration

For the Edesy → Bolna hybrid demonstration, the flow is:

1. **Intake and confirmation:** Edesy gathers crop, quantity, village, quality, harvest date, farmer price floor, and pickup preference. It must receive an explicit confirmation and a specific harvest date.
2. **Secure handoff:** Edesy's receiver checks `EDESY_WEBHOOK_SECRET`, persists the intake, and forwards only a complete confirmed listing to the Bolna service.
3. **Backend validation:** the orchestration API checks the shared tool token, input fields, configured scenario, and buyer allowlist. Duplicate handoffs are handled idempotently.
4. **Buyer-call dispatch:** the backend creates a durable run and requests outbound calls from Bolna for configured buyer numbers. Calls are bounded by the concurrency setting and run deadline.
5. **Execution tracking:** Bolna execution webhooks are authenticated. For terminal updates, the service fetches and verifies the execution record before trusting extracted terms. A recovery loop checks unresolved executions.
6. **Quote validation and ranking:** incomplete or non-firm quotes, quotes that do not cover the requested lot and grade, and quotes below the farmer's minimum are excluded. Remaining offers are ranked and stored; missing or failed buyer calls do not become offers.
7. **Result delivery:** the completed or partial result is sent to the configured Telegram chat, with delivery state recorded. The result is provisional and requires farmer review.

The Edesy handoff is structured data over HTTPS. It does not transfer call audio to the backend or speak the buyer result back through the Edesy call. The current demo scenario is configured for onion; other crops need a matching scenario and buyer configuration before they can be handed off successfully.

## Architecture and repository map

```text
Farmer voice / text input
  ├─ Edesy webhook receiver ─────────────┐
  ├─ Bolna farmer intake tool ────────────┤
  └─ Exotel structured handoff ──────────┤
                                          v
                               FastAPI orchestration service
                         validate → persist → dispatch → recover
                                          |
                                Bolna buyer voice agent(s)
                                          |
                                verified execution results
                                          v
                         quote validation → rank → notify
                            PostgreSQL       Telegram

Standalone decision_engine:
  listing + supplied trader offers + market/route/weather data
       → estimated costs and net return → ranked decision output
```

| Path | Contents |
| --- | --- |
| [`telephony/`](telephony) | Provider adapters, call contracts, FastAPI webhook apps, and Bolna/Edesy integrations. |
| [`orchestration/`](orchestration) | Local workflow configuration and command-line interface. |
| [`agents/`](agents) | Typed domain models, intake extraction, localization, and negotiation logic. |
| [`decision_engine/`](decision_engine) | Standalone input validation, data enrichment, net-return calculation, ranking, and Telegram formatting. |
| [`data/`](data) | Fictional scenarios and sample fixtures. |
| [`db/`](db) | PostgreSQL schema and persistence operations. |
| [`notifications/`](notifications) | Telegram notification client. |
| [`prompts/`](prompts) | Example Bolna function configuration and agent prompts. |
| [`docs/`](docs) | Architecture notes, provider contracts, and setup guides. |
| [`tests/`](tests) | Unit, workflow, integration-adapter, and webhook tests. |
| [`examples/`](examples) | Sample decision-engine input JSON. |
| [`compose.yaml`](compose.yaml) | Local PostgreSQL service. |

The orchestration and decision logic are ordinary Python with Pydantic models; independent simulated negotiations use `asyncio`. Provider-specific behavior is kept at the telephony and data-source boundaries. The local workflow simulator does not require a voice provider.

## Get started

### Requirements

- Python 3.11 or newer
- PostgreSQL is optional for local simulation and required for persisted/live workflows
- Docker Compose is optional for running the included local PostgreSQL service

Create and activate an environment, then install the project and development dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`.

### Run the local simulation

List and inspect the fictional scenarios:

```bash
python -m orchestration.cli list
python -m orchestration.cli show nashik-onion-001
```

Run the complete deterministic workflow without PostgreSQL:

```bash
python -m orchestration.cli run nashik-onion-001 --no-db
```

Add `--json` to `run` for machine-readable output. Replay scripted intake through local simulated speech adapters with:

```bash
python -m orchestration.cli voice-demo nashik-onion-001
```

This local voice demo uses no phone, microphone, provider API, or external voice service.

### Run the standalone decision engine

The included example uses synthetic data and runs without external API credentials:

```bash
python -m decision_engine examples/decision_engine_onion.json
```

For engine inputs, assumptions, output fields, optional route/weather enrichment, and Telegram preview, see [`docs/DECISION_ENGINE.md`](docs/DECISION_ENGINE.md). This command is independent of the Edesy/Bolna call workflow.

## Services and integrations

### Run the Bolna orchestration service

Install the optional voice dependencies and start PostgreSQL:

```bash
python -m pip install -e ".[voice]"
docker compose up -d postgres
cp .env.example .env
```

Set the required values in `.env`, load them into the shell, then start the service:

```bash
set -a
source .env
set +a
VOICE_PROVIDER=bolna python -m telephony.server
```

The Bolna service listens on port `8000`. Important settings for the hybrid flow include:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection shared by the Bolna and Edesy services. |
| `BOLNA_API_KEY` | Authenticates outbound call requests and execution lookups. |
| `BOLNA_BUYER_AGENT_ID` | Configured Bolna buyer agent. |
| `BOLNA_TOOL_TOKEN` | Bearer token for inbound listing handoffs. |
| `BOLNA_WEBHOOK_TOKEN` | Separate token for Bolna execution webhooks. |
| `BOLNA_DEMO_BUYERS` | Explicit scenario-buyer ID to consenting role-play phone mappings. |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Configured result destination. |
| `VOICE_PUBLIC_BASE_URL` | Public HTTPS base URL used by provider webhook configuration. |
| `BOLNA_MAX_CONCURRENT_CALLS`, `RUN_DEADLINE_SECONDS` | Call concurrency and run timeout limits. |

The complete environment template is [`.env.example`](.env.example). Never commit real credentials, tokens, or buyer phone numbers. For Bolna dashboard setup, callback configuration, limitations, and rehearsal steps, use [`docs/BOLNA_SETUP_AND_EDGE_CASES.md`](docs/BOLNA_SETUP_AND_EDGE_CASES.md).

### Edesy intake receiver

The receiver is a separate process on port `8001`. Start it in another shell with the shared database URL and secret configured:

```bash
VOICE_PROVIDER=edesy python -m telephony.server
```

Configure Edesy's webhook to call `POST /webhooks/edesy` over public HTTPS and send the configured `EDESY_WEBHOOK_SECRET`. The receiver forwards a confirmed listing to the Bolna service at `BOLNA_INTERNAL_URL` (default `http://127.0.0.1:8000`). Both services need the same database and `BOLNA_TOOL_TOKEN`. See the Edesy section in [`docs/BOLNA_SETUP_AND_EDGE_CASES.md`](docs/BOLNA_SETUP_AND_EDGE_CASES.md) and the payload fields enforced in [`telephony/edesy_routes.py`](telephony/edesy_routes.py).

### Other intake and voice paths

- **Bolna farmer agent:** submits its confirmed listing directly to `POST /integrations/bolna/start-demo`.
- **Exotel handoff:** submits structured confirmed listing data to `POST /integrations/exotel/start-demo`. See [`prompts/exotel_farmer_handoff.md`](prompts/exotel_farmer_handoff.md).
- **Twilio inbound voice:** configure `VOICE_PROVIDER=twilio` and Twilio/Sarvam settings, then expose the webhook server at a public HTTPS URL. The app records short turns, transcribes them with Sarvam, applies the deterministic intake flow, and responds with audio.
- **KooKoo developer-line demo:** configure `VOICE_PROVIDER=kookoo` and Sarvam/KooKoo settings. This uses a turn-based recording callback, not live streaming or barge-in.

These voice adapters are distinct from the Edesy → Bolna buyer-call hybrid. See [`.env.example`](.env.example), [`docs/INDIAN_PHONE_CALL_INTEGRATION_OPTIONS.md`](docs/INDIAN_PHONE_CALL_INTEGRATION_OPTIONS.md), and [`docs/PROVIDER_CONTRACTS.md`](docs/PROVIDER_CONTRACTS.md) for provider-specific configuration and contracts.

## HTTP endpoints

The following routes are implemented across the service apps:

| Method | Route | Service / purpose |
| --- | --- | --- |
| `GET` | `/healthz` | Health and configuration status for the running service. |
| `POST` | `/webhooks/edesy` | Edesy confirmed-listing webhook (Edesy app). |
| `POST` | `/integrations/edesy/start-demo` | Authenticated Edesy-to-Bolna listing handoff (Bolna app). |
| `POST` | `/integrations/bolna/start-demo` | Authenticated Bolna farmer-agent handoff (Bolna app). |
| `POST` | `/integrations/exotel/start-demo` | Authenticated Exotel listing handoff (Bolna app). |
| `POST` | `/webhooks/bolna/executions` | Authenticated Bolna execution updates (Bolna app). |
| `GET` | `/bolna/runs/{run_id}` | Inspect a persisted demo run (Bolna app). |
| `POST` | `/twilio/voice` | Twilio inbound call webhook (Twilio app). |

KooKoo routes and the decision engine's local command interface are documented in their respective modules and guides. Provider-facing routes require the configured authentication and a reachable HTTPS deployment for real callbacks.

## Data and decision rules

### Live call orchestration

The backend does not treat arbitrary extracted text as a confirmed offer. It validates structured fields, checks buyer-call results against the configured buyer and run, excludes incomplete/non-firm or unsuitable terms, and keeps the farmer's minimum price out of the buyer-agent context. The current configured demo scenario supports onion; configure a matching scenario and buyer set before using another crop.

### Standalone decision engine

The decision engine accepts a confirmed listing plus supplied trader offers, optional market benchmarks, transport assumptions, and optional weather data. It can estimate farmer-paid transport, calculate gross/net returns, filter offers, and select a lower-risk operating date within the stated storage window. Optional live enrichment uses route/geocoding and weather APIs; it does not supply current market prices or find buyers. Freight rates are configurable assumptions that need local calibration. Review [`docs/DECISION_ENGINE.md`](docs/DECISION_ENGINE.md) for the exact contract and limits.

### Synthetic simulation

The sample catalog contains four fictional farmer scenarios speaking Marathi, Punjabi, Tamil, and Telugu, with three simulated buyers per scenario. The rule-based intake logic also recognizes supported crop/quantity/price expressions in Hindi and English, including mixed-language phrases. Simulation prices, buyer profiles, and commercial terms are test fixtures, not market data or real offers.

## Database

The application supports PostgreSQL persistence; SQLite is not supported. The local Compose file exposes PostgreSQL on port `5433`:

```bash
docker compose up -d postgres
export DATABASE_URL='postgresql+psycopg://krishi:krishi@localhost:5433/krishi_awaaz'
python -m orchestration.cli db-init
```

The schema stores scenario participants and listings, simulation runs and events, negotiation messages and offers, and live voice-call state and transcripts. Schema creation currently uses SQLAlchemy metadata; production schema evolution should use migrations.

## Development

Install development and optional groups as needed:

```bash
python -m pip install -e ".[dev]"
python -m pip install -e ".[voice]"       # FastAPI and telephony adapters
python -m pip install -e ".[telegram]"    # standalone Telegram delivery dependency
```

Useful command-line entry points are `krishi-sim` for the scenario workflow, `krishi-voice` for the webhook service, and `krishi-decide` for the standalone decision engine. The equivalent `python -m ...` commands are shown above.

Tests and local verification are available in [`tests/`](tests/) and [`scripts/`](scripts/). Run the project test script with `./scripts/run_tests.ps1` on PowerShell environments; individual pytest commands can be used on other platforms. The PostgreSQL integration test requires a disposable local database and is opt-in. Do not run provider-backed calls against real phone numbers as part of ordinary local development.

## Privacy, safety, and prototype boundaries

- Use only consenting participants for live role-play calls and explicitly allowlisted numbers.
- Provider credentials and webhook secrets belong in local environment configuration, not source control.
- Voice services may process call recordings/transcripts with configured third-party speech providers. Review the applicable provider terms and project retention settings before any real-farmer use.
- The live call backend and standalone engine provide decision support; they do not execute sales, guarantee prices, verify a buyer's real-world identity, or transfer funds.
- Synthetic scenario prices are not current mandi rates. The decision engine only considers market/trader information supplied to it and labels its assumptions/warnings.
- A production farmer-facing service needs field validation, reliable live market data, calibrated logistics costs, multilingual evaluation, deployment security, consent and retention review, and operational support.

## Further documentation

- [Project status and architecture](docs/PROJECT_STATUS_AND_ARCHITECTURE.md)
- [Bolna setup and edge cases](docs/BOLNA_SETUP_AND_EDGE_CASES.md)
- [Standalone decision engine](docs/DECISION_ENGINE.md)
- [Provider contracts](docs/PROVIDER_CONTRACTS.md)
- [Indian phone-call integration options](docs/INDIAN_PHONE_CALL_INTEGRATION_OPTIONS.md)
- [Complete project guide](docs/KRISHI_AAWAZ_COMPLETE_PROJECT_GUIDE.md)
