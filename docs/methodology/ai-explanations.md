# AI tactical explanations

TACTIQ keeps statistical truth in the deterministic analytics and insight rules. An optional provider selects an evidence ordering and a permitted tactical hypothesis. The server validates that selection and renders all numerical statements from the original evidence. The provider cannot supply free-form factual claims or edit metrics.

## Flow

StatsBomb events → normalized records → deterministic analytics → evidence-backed insight → bounded evidence packet → provider selection → validation → server-rendered explanation → API → optional card panel.

The OpenAI provider uses the Responses API with a strict Pydantic output schema. The SDK is optional for ordinary deterministic use. Its provider boundary lives in `backend/tactiq_explanations/provider.py`. The explanation service does not change the stored match or insight.

## Configuration

Install the optional SDK in the project virtual environment with `python -m pip install -r requirements-ai.txt`. Set server environment variables in the process that runs FastAPI.

| Variable | Purpose |
| --- | --- |
| `TACTIQ_AI_PROVIDER` | `openai`, the default provider |
| `TACTIQ_AI_MODEL` | Required model ID supporting Responses structured outputs |
| `OPENAI_API_KEY` | Required server-side credential |
| `TACTIQ_AI_TIMEOUT` | Seconds, 1–60, default 20 |
| `TACTIQ_AI_REQUESTS_PER_MINUTE` | Process-wide request limit, 1–60, default 6 |

The application reads environment variables from its process. The example file is a template and is not automatically loaded. Configure secrets through a secure local environment or deployment secret store. Never put credentials in a Vite variable, source file or Git commit. Select a currently supported model for your account using the [structured outputs documentation](https://developers.openai.com/api/docs/guides/structured-outputs). Provider calls may incur charges.

## Evidence and output

The packet includes match and competition context, team and player IDs, insight ID, category, rule and version, metric values and units, periods, zones, selected source event IDs, sample size, coverage, methodology, limitations and source revision and snapshot fingerprint. Evidence IDs are examples of underlying events and may be limited by the insight rule. Counts use the full rule sample. Packets larger than 24 KB, missing provenance, invalid references or values, and samples below three return insufficient evidence.

The provider returns an insight ID, evidence indices, entity IDs, periods, zones and one allowed interpretation code. Validation requires the original insight ID, every evidence index exactly once, unique supported references, valid periods and zones, and an allowed interpretation. Extra fields are rejected. Missing metric values cannot become zero. Factual values are copied from the packet. Hypothesis text comes from a restricted server vocabulary and is explicitly labeled as possible interpretation.

The public response contains status, evidence fingerprint, and an explanation with insight ID, summary, evidence explanation, tactical interpretation, limitations, confidence label, provider, model and UTC generation time. Confidence is a coverage and sample heuristic. Incomplete coverage is Limited. Complete samples of at least 30 with two or more evidence rows are High, samples of at least 10 are Moderate, and smaller samples are Limited. These labels are not statistical confidence intervals.

## Reliability and cost

Generation is on demand. A five-minute, bounded in-memory cache keys responses by the full packet fingerprint, provider and model. Concurrent requests for the same key and requests beyond the process limit are throttled. Failed calls are not cached. The SDK has automatic retries disabled. Timeouts, rate limits, unavailable configuration and invalid output return sanitized errors. The original deterministic insight remains available.

The service sends the packet to the configured external provider with response storage disabled in the request. Review the provider's data policies and costs before enabling it. The cache and throttle are per process and do not coordinate across workers. Public deployment needs authentication, shared quotas and deployment-level abuse controls. Event data cannot establish player intent, coaching instructions or causation.

## Verification

Offline tests use a fake provider or a mocked SDK boundary. They do not verify an external model response or require a paid key. Use a configured server credential and compatible model to verify live generation separately. The deterministic renderer remains responsible for all numerical claims.
