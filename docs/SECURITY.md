# Security model

## Important limitation

Open Co-Work is not a sandbox, container isolation layer or privilege boundary. Its subprocesses run with the permissions of the user who launched it. Cloud operations use the permissions granted to the configured cloud identity. A compromised model, prompt injection, malicious repository content or unsafe user request may still cause harm within those permissions.

Do not treat the safeguards as a guarantee. Review the source, use disposable environments first, and avoid production credentials until you have assessed the threat model.

## Command execution

- Subprocesses are invoked with argument arrays and `shell=False`.
- The direct command interface rejects shell control operators, pipelines, redirects and command substitution.
- Recognized dangerous command patterns are blocked; recognized destructive patterns require confirmation unless a narrowly scoped internal test override is active.
- Dry-run previews supported operations but is not a substitute for review.
- Audit entries are redacted, but redaction is not a guarantee that every secret format will be recognized.

Shell operators are intentionally unavailable in `run_command`. Use dedicated tools for common operations such as file search, Git, Docker, tests and cloud inventory.

**Arbitrary executables remain powerful.** A user or model may invoke an interpreter or another program that itself performs filesystem, network or cloud actions. Run the application as an unprivileged user and apply OS-level restrictions when stronger isolation is required.

## Filesystem protections

File mutation tools check resolved paths against protected system roots. This includes descendants and symlink-resolved destinations. The home directory itself is protected, while normal project files below it remain available. File edits create backups where supported.

These checks are application-level guardrails, not an OS security boundary. Other tools and subprocesses may have different filesystem access.

## Cloud credentials and IAM

- Prefer short-lived roles, profiles, workload identities or keyrings over long-lived static keys.
- Grant read-only permissions for inventory and audit workflows.
- Separate read and write identities. Do not give a demo environment administrator access.
- Review the exact API actions used by enabled tools and the CLI permissions they inherit.
- Confirm resource identifiers, regions and estimated costs before mutating resources.
- Rotate credentials immediately if exposed.

## Reporting

Do not include credentials, private keys, account IDs or sensitive logs in public issues. Report security problems privately to the repository maintainer where possible.
