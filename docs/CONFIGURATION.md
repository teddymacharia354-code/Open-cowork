# Configuration

Configuration is loaded from environment variables and an optional project `.env` file. Copy `.env.example` to `.env` and set only the values you need. Do not commit secrets.

## Providers

Provider modules are loaded from `providers/`. Configure one or more API keys from the provider-specific variables in `.env.example`. Local providers such as Ollama or an OpenAI-compatible local server can be used when configured and running.

Useful commands:

```text
/providers
/providers --refresh
/model
/model gemini
/status
```

The router uses the configured order, provider availability, cooldowns and failover behavior. A provider being listed does not mean its account has quota or that every model supports tool calling. Model availability and pricing can change; consult the provider's current documentation.

## Common settings

The authoritative list and defaults are in [`.env.example`](../.env.example). Common settings include:

- `LLM_ORDER`, `LLM_PRIMARY`: provider priority and preferred provider.
- `LLM_COMPLEXITY_ROUTING`: choose provider routing by request complexity.
- `LLM_TIMEOUT`, `LLM_LOCAL_TIMEOUT`: request deadlines.
- `LLM_COOLDOWN`, `LLM_HEALTH_TTL`: failover and health-cache behavior.
- `<PROVIDER>_API_KEY`, `<PROVIDER>_MODEL`: provider credentials and optional model pinning.
- `MEMORY_BACKEND=json|postgres`: local JSON or shared PostgreSQL memory.
- `MEMORY_DATABASE_URL`, `MEMORY_NAMESPACE`: PostgreSQL connection and namespace.
- `OPEN_COWORK_DATA_DIR`: override the local application data directory.

## PostgreSQL memory

Install the optional dependency:

```bash
python -m pip install -e ".[postgres]"
```

The repository includes `docker-compose.memory.yml`. Review it and configure a strong database password before starting it. Keep the database port bound to localhost unless you have deliberately designed and secured remote access. Use a separate namespace for each workspace. JSON memory is the simpler default for a single local process.

## Costs

The application is open source; API usage is not necessarily free. Hosted LLM providers may charge for tokens, and cloud APIs/resources can incur separate charges. Check current pricing, quotas and billing settings with each provider.
