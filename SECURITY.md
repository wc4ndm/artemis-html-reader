# Security Policy

## Reporting a vulnerability

Please report suspected security vulnerabilities through the repository host's private vulnerability-reporting channel, such as a private GitHub Security Advisory. Do not open a public issue for an undisclosed vulnerability.

Include:

- the affected commit or release and your operating system/Python version;
- the command or workflow involved;
- a minimal reproduction using synthetic, non-proprietary files;
- the expected and actual behavior; and
- any relevant logs, with personal paths and sensitive values removed.

Do not attach game scripts, game assets, generated readers, or other proprietary material. If private reporting is unavailable, contact the maintainers through the repository's listed non-public contact method rather than posting details publicly.

## Scope

This is a local file-processing tool rather than a network service. Security reports are particularly important for issues involving:

- HTML, script, or markup injection into generated readers;
- path traversal or reads/writes outside the selected input and output locations;
- unsafe handling of malformed AST, TOML, JSON, or image files;
- unintended network access by a generated reader; and
- accidental inclusion of unreviewed or out-of-scope resources.

Use only legally obtained input. Do not send copyrighted source material as part of a report.

## Local-file precautions

Treat AST files, configuration, whitelists, and images as untrusted input unless you know their provenance. Run the tool in an account and directory with only the access needed for the task. Keep source material in ignored local directories, inspect generated HTML before sharing it, and review `qa.json` after verification.

The image whitelist records **manual review decisions only**. It does not automatically detect HCG or other sensitive imagery, and verification is not a substitute for human content review.

## Fixes and supported code

Security fixes are applied to the project's current maintained code. Use the latest available revision or release and check the repository history for security-related changes. No support commitment is made for unmaintained forks or older revisions.
