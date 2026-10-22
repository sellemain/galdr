# Security Policy

## Reporting Scope

Report vulnerabilities affecting an installed Galdr version or current source. Include the affected version and installation source when known. Artifact availability is tracked separately by [GitHub Releases](https://github.com/sellemain/galdr/releases), [PyPI](https://pypi.org/project/galdr/), [ClawHub](https://clawhub.ai/sellemain/galdr), and [GHCR](https://github.com/sellemain/galdr/pkgs/container/galdr); publication may differ across these destinations. This is not a support or end-of-life schedule.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Contact [galdr@sellemain.com](mailto:galdr@sellemain.com).

If GitHub private vulnerability reporting is enabled for the repository, you may also use the private reporting flow from the repository security tab.

Include:
- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Any suggested fix (optional)

We review vulnerability reports as promptly as capacity allows. Response and remediation times depend on severity and complexity; no fixed timeline is guaranteed.

## Data and Network Behavior

`galdr listen` analyzes a local audio file with local signal-processing modules; the Python `listen()` API does likewise. `galdr assemble` reads local analysis/context and prints or writes a prompt. These paths do not themselves upload audio to a model. Local results, legacy or operator-supplied context, and generated prompts may contain sensitive material; review them before sharing or piping a prompt to another tool.

Network access depends on the operation:

- `galdr listen`, `assemble`, `packet`, `catalog`, `cache`, and `doctor` do not fetch source media or upload audio. Galdr 0.8.0 takes local audio files only; it no longer includes a downloader, visual-frame extractor, or lyric provider.
- `galdr inner-ear` is an explicit model-audio operation. It sends the selected audio file and listening contract to Gemini or OpenRouter; OpenRouter may route to its selected model provider. Gemini uses a temporary file upload and Galdr attempts deletion afterward, but provider retention and deletion are not guaranteed by Galdr.
- A caller that sends an assembled prompt to an external model sends its contents under that tool's own network and data policies.

CLI startup places Numba and uv runtime caches under `$XDG_CACHE_HOME/galdr/` (or `~/.cache/galdr/` by default), unless their own cache-directory environment variables are set. If the chosen cache directory cannot be created, the CLI falls back to the system temporary directory. The Docker image sets `XDG_CACHE_HOME=/cache`; its cache is disposable and separate from bind-mounted audio, analysis, and catalog data. Cache location does not govern provider retention or erase local outputs.

Galdr's own source does not implement usage telemetry for these commands. That is a claim about Galdr's code, not about dependencies, external providers, or caller-configured tools. Do not infer zero network activity or third-party telemetry from it.

These are operation descriptions, not an exhaustive destination list or a network firewall. Third-party libraries, model providers, user-selected model IDs, and caller-configured tools/endpoints have their own behavior. Run with network isolation if an enforceable no-egress boundary is required.

CLI analysis and assembly validate track slugs. The Python `listen()` API and other direct library calls do not all enforce those checks, so validate untrusted names and paths before passing them in. Legacy `context.json` is retained across reanalysis; lyric and visual fields in it are ignored by 0.8.0 prompt and evidence-packet assembly rather than deleted from user data.
