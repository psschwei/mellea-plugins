# Mellea Plugins

Example plugins for the [Mellea](https://github.com/generative-computing/mellea) hook system. These require the plugin system introduced in [PR #582](https://github.com/generative-computing/mellea/pull/582).

Each plugin lives in its own directory with a config, implementation, README, and runnable example. 

## Plugins

### Security & Compliance

| Plugin | Description |
|--------|-------------|
| `pii_redaction_plugin` | Detects and redacts personally identifiable information (SSNs, credit cards, emails, etc.) from inputs and outputs. |
| `content_policy_filter` | Blocks requests containing prohibited terms or topics using regex, exact, and fuzzy matching. |
| `authorization_guard` | Role-based access control for LLM operations, restricting model access and features by user/role. |
| `input_sanitization` | Strips HTML/script tags, detects injection attempts, normalizes unicode, and enforces length limits on user input. |
| `output_validation` | Checks responses for policy violations, toxicity, and sensitive data leakage before returning them. |
| `prompt_injection_detector` | Identifies and blocks prompt injection and jailbreak attempts via pattern matching and anomaly detection. |

### Reliability & Performance

| Plugin | Description |
|--------|-------------|
| `token_budget_enforcement` | Limits token usage per session/user/globally with strict, warn, or downgrade enforcement modes. |
| `rate_limiter` | Throttles requests using token bucket and sliding window algorithms with per-user and per-model limits. |
| `retry_with_backoff` | Retries failed requests with exponential backoff and jitter, only on transient errors. |
| `circuit_breaker` | Disables failing backends temporarily (closed/open/half-open state machine) to prevent cascading failures. |
| `semantic_caching` | Caches responses for semantically similar prompts using embedding-based similarity search. |
| `fallback_router` | Switches to backup models when the primary fails, with health-based routing and capability matching. |

### Observability & Monitoring

| Plugin | Description |
|--------|-------------|
| `audit_logger` | Structured JSON logging across all hooks with automatic PII redaction and correlation IDs. |
| `telemetry_collector` | Exports metrics via OpenTelemetry, Prometheus, and DataDog/New Relic integrations. |
| `generative_slot_profiler` | Tracks per-function latency, token usage, and success/failure rates. |
| `cost_tracker` | Calculates real-time costs with per-user, per-session, and per-model breakdowns. |
| `latency_monitor` | Tracks response latency percentiles (p50/p95/p99) and alerts on SLA violations. |

### Quality & Testing

| Plugin | Description |
|--------|-------------|
| `ab_testing_framework` | Splits traffic between model variants with statistical significance testing and automated winner selection. |
| `hallucination_detector` | Flags potentially incorrect responses using consistency checking and confidence scoring. |
| `output_quality_scorer` | Rates response quality on relevance, coherence, and accuracy using heuristics or LLM-as-judge. |

### Advanced Features

| Plugin | Description |
|--------|-------------|
| `dynamic_model_routing` | Routes requests to model tiers (fast/balanced/premium) based on prompt complexity and cost constraints. |
| `rag_context_injector` | Retrieves and injects relevant context from vector stores before generation. |
| `tool_usage_monitor` | Tracks per-tool invocation counts, success rates, and costs. |
| `multi_model_ensemble` | Combines outputs from multiple models using voting or confidence-based selection. |
| `adaptive_sampling` | Dynamically adjusts temperature and top_p based on task complexity. |
