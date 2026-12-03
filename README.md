# Open Co-Work

**A terminal-native AI operations assistant for developers and infrastructure operators.**

Open Co-Work turns natural-language requests into calls to real local tools: Git, Docker, files, system utilities, cloud CLIs and selected cloud APIs. The model interprets the request and explains results; commands and API calls perform the work. It is a CLI/REPL application, not a desktop app or a fully autonomous infrastructure platform.

- **Use it with or without an LLM.** Direct commands and dedicated tools work offline; connect a provider for natural-language tool selection and planning.
- **One interactive session.** `cowork`, `chat.sh` and `python agent.py` use the same application and persistent in-process Agent/Router during the REPL.
- **Operational safeguards.** Dry-run mode, confirmation for supported destructive operations, protected filesystem paths and a redacted audit log.
- **Bring your own provider.** Supports configured hosted and local model providers; see [provider configuration](docs/CONFIGURATION.md).

> **Cost note:** Open Co-Work is MIT-licensed software. That does not make hosted model APIs, cloud API requests, compute, storage, network traffic or other infrastructure free. Check provider and cloud pricing before enabling them.

## Quick start

Requires Python 3.10+ and Git.

```bash
git clone https://github.com/teddymacharia354-code/Open-cowork.git ~/open-cowork
cd ~/open-cowork
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env
python agent.py --test
python agent.py
```

The app can start without a provider. In that mode, use direct commands such as `!git status` or call a tool with `/tool <name> key=value`. To use natural-language tool selection, add a provider key to `.env` and restart. Never commit `.env`.

See [Installation](docs/INSTALLATION.md) for Linux/macOS setup, launchers and troubleshooting.

## Try it

Start the REPL with `cowork`, `./chat.sh` or `python agent.py`.

```text
/status
/tools
git status
docker ps
why is my disk full?
plan: inspect my deployment
/dry-run on
```

- `cowork "check my Docker containers"` runs a one-shot request.
- `cowork --dry-run "..." ` previews supported command execution.
- `chat: explain blue/green deployment` asks a question without enabling tools.
- `!git status` runs one direct command through the execution policy.
- `/tool aws_ec2_list region=us-east-1` calls a specific tool.

**Command execution is shell-free:** direct commands are parsed into arguments and run without a shell. Pipes, redirects, command substitution and compound shell expressions are intentionally rejected. Run one command at a time or use a dedicated tool.

## What it can do

| Area | Examples |
|---|---|
| Development | Run tests, install project dependencies, scaffold common app layouts, inspect errors |
| Git | Status, diff, branches, commits, pull/push, clone, stash and authentication helpers |
| Docker | Containers, images, logs, compose, health checks, builds and confirmed cleanup |
| AWS | EC2 inventory and power actions, S3 listing, cost summary, security-group audit, EBS, CloudWatch logs, Elastic IP and RDS inventory |
| Other clouds | Read-only DigitalOcean, Hetzner and GCP CLI inventory when their CLIs are installed and authenticated |
| System | Disk/memory/process overview, ports, logs, service and cron helpers, monitoring |
| Files | List/read/search/create/edit/copy/move/delete/chmod with backups and protected-path checks |

The available tools are listed by `/tools`; actual cloud access depends on installed SDKs/CLIs, credentials, IAM permissions, account configuration and region. Cloud inventory is not a complete cloud governance or infrastructure-as-code solution. See [Cloud capabilities](docs/CLOUD.md).

## Safety and limitations

Open Co-Work is **not a sandbox**. Subprocesses run as the operating-system user that launched it, and cloud API calls use the permissions of the configured identity. The safeguards are defense-in-depth, not a guarantee that every harmful action is impossible. Arbitrary programs (including interpreters) can still perform actions permitted to that user. Use least-privilege cloud identities, test on disposable resources, review plans and commands, and do not connect production credentials until you have independently reviewed the code and policies.

The command runner rejects shell control syntax and applies a hard-block/confirmation policy to recognized commands. File tools refuse protected system paths and their descendants while allowing ordinary files inside a user's home directory. Not every tool or cloud API has the same confirmation semantics; read [Security model](docs/SECURITY.md) before use.

## Documentation

- [Installation and first run](docs/INSTALLATION.md)
- [Configuration and LLM providers](docs/CONFIGURATION.md)
- [Cloud and infrastructure tools](docs/CLOUD.md)
- [Security model and operational guidance](docs/SECURITY.md)

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
python agent.py --test
```

Python 3.10, 3.11 and 3.12 are the supported CI targets. Contributions should include regression tests for behavior and safety changes.

## Project status

Open Co-Work is an evolving open-source project. It provides a terminal REPL, tool registry, multi-provider routing/failover, local or optional PostgreSQL memory, and a growing set of operational tools. It does not currently provide a complete Terraform-style lifecycle engine, universal multi-cloud coverage, autonomous production changes, or a graphical desktop interface.

## License

MIT. See [LICENSE](LICENSE).
