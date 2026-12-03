# Installation and first run

## Requirements

- Python 3.10 or newer
- Git
- Linux or macOS (Windows may work through WSL; it is not a primary CI target)

## Install from source

```bash
git clone https://github.com/teddymacharia354-code/Open-cowork.git ~/open-cowork
cd ~/open-cowork
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp .env.example .env
python -m pytest -q
python agent.py
```

The editable install exposes the `cowork` and `open-cowork` commands in the active environment. The source launchers `./chat.sh` and `./cowork` are also available.

## First run without an LLM

No provider key is required to start. Run:

```bash
python agent.py --no-llm
```

Use `!git status` for a direct command or `/tools` and `/tool <name> key=value` for registered tools. Natural-language tool selection and plan generation require a reachable configured model.

## Enable an LLM

1. Copy `.env.example` to `.env` if you have not already.
2. Add a key for one supported provider, for example `GEMINI_API_KEY=...` or `GROQ_API_KEY=...`.
3. Restart Open Co-Work and run `/providers` (or `/providers --refresh`) to inspect provider health.

Never paste API keys into chat, commit `.env`, or include secrets in issue reports. See [Configuration](CONFIGURATION.md) for provider variables and model selection.

## Launchers

- `python agent.py` or `cowork`: interactive REPL when no prompt is supplied.
- `cowork "request"`: one-shot request.
- `./chat.sh`: starts the same interactive REPL.
- `python agent.py --dry-run`: starts with dry-run enabled.
- `python agent.py --test`: built-in smoke tests.
- `python -m pytest -q`: full pytest suite.

The launchers locate the application relative to their own files and preserve the directory from which you start them. This is the working directory for project and file tools.

## Troubleshooting

- **No provider configured:** direct commands and registered tools still work; configure a provider for natural-language tool use.
- **Provider unavailable:** run `/providers --refresh`, check network access, key validity and provider quotas.
- **Missing CLI:** use `/tool toolchain` to inspect installed tools and installation hints.
- **Wrong Python environment:** activate `.venv` before installing or running the app.
- **PostgreSQL memory unavailable:** the app can fall back to local JSON memory; see [Configuration](CONFIGURATION.md).
