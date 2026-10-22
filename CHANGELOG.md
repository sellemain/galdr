# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.8.0] - 2026-10-21

### Changed
- Raise the minimum supported Python version to 3.11; Python 3.10 cannot use the fixed Pillow 13 dependency line.
- Accept local audio files, including MP3, WAV, FLAC, OGG, M4A, and AIFF, as the sole media input. `galdr listen` and the Python `listen()` API remain the entry points; filename-derived CLI slugs now sanitize ordinary spaces and punctuation.
- Assemble audio-derived evidence by default without a mode switch. An explicit `--context-file` JSON object or Python context dict may add caller-supplied metadata/background/data, labeled separately from Galdr measurements. Existing `context.json` is preserved as opaque user data across reanalysis but never included implicitly; lyric and video-frame fields are ignored by prompt and packet assembly.
- Store the analyzed local audio path in `galdr-complete.json` so cache repair and evidence packets can identify the local source without platform metadata.
- Update CLI, Python API defaults, prompt templates, documentation, Docker image, CI, and agent skill for the audio-only contract.

### Removed
- Platform-specific media acquisition, video-frame extraction, and caption/lyric providers, including the `fetch`, `frames`, and `update-deps` commands.
- Lyrics modes, `lyrics-study` lens, and the `blind`/`full`/`context` assembly mode switch. Acoustic vocal evidence and optional text-free vocal timing remain.

## [0.7.2]

This section describes the 0.7.2 source changes. Release pages and registries establish artifact availability; package, skill, and container publication may occur separately.

### Changed
- Refresh compatible locked dependencies, including the audio analysis, catalog, optional AI adapter, and development toolchains.
- Update package and skill version metadata to 0.7.2 and link the existing synchronized listening examples from the README.
- Correct security guidance for operation-specific data egress, disposable runtime caches, and the limits of Galdr's own telemetry claims; the documented paths are not a destination allowlist or a no-egress guarantee.

### Fixed
- Bind optional audio-witness packets to stored analysis track labels and source-byte SHA-256 metadata during assembly, rejecting known conflicts. Missing or legacy identity is explicitly partial or unverified; matching metadata does not authenticate a witness or prove the exact decoded audio bytes.
- Stage prompt and provenance file outputs before replacement; on ordinary write failure, attempt to restore prior files and report any retained recovery backup if rollback fails. This is not a crash-durable multi-file transaction.
- Preserve fetched and annotated `context.json` across successful `listen` reanalysis, including the documented `fetch --analyze` flow. Generated analysis is staged, then promoted with two sequential renames; readers may briefly find the canonical path absent. Failed promotion attempts to restore the prior directory, without crash-durability guarantees.
- Correct `chroma_motion` to preserve absolute windowed adjacent-chroma cosine distance. New harmony summaries and stream entries carry `chroma_motion_semantics: absolute_cosine_distance_v1`; older untagged, track-normalized values require re-analysis before comparison.
- Keep report/catalog `surface_balance` as its historical unsigned percussive fraction while adding explicit `percussive_fraction` and `surface_balance_signed`; stream and ARC retain signed balance. Existing catalogs are not rewritten.
- Derive pressure summary percentages from active stream `pressure_state` labels, excluding silence/unknown. New summaries carry `pressure_summary_semantics: stream_labels_active_v1`; old untagged percentages remain legacy values. ARC uses a separate coarse pressure classification.
- Align the skill's license metadata with the project's MIT license and include the MIT notice in the distributable skill bundle.
- Correct documentation, agent reference, bundled skill, and generated prompt glossary for actual attention/pressure windows, emitted event fields, pitch-class concentration, overtone coverage/fit, and track-relative harmonic pull. This changes wording only, not calculations or artifact schema.

## [0.7.1] - 2026-08-26

### Added
- An official non-root Docker runtime with bind-mounted workspace storage, disposable cache support, CI smoke coverage, and immutable GHCR release tags.
- Environment overrides for audio, analysis, and catalog directories, plus a `galdr-complete.json` marker written only after requested analysis modules finish successfully.
- Matching GitLab and GitHub quality gates for Ruff formatting, the supported Python matrix, dependency vulnerabilities, committed secrets, and filesystem or configuration vulnerabilities.
- Staged analysis promotion: each listen run writes to a hidden sibling directory before renaming the prior `analysis/<slug>/` aside and moving the staged result into place. Failures before promotion preserve the prior result; failed promotion attempts restoration. The canonical path can be briefly absent between renames, and promotion is not crash-durable.

### Documentation
- Added Docker quick starts, storage and ownership guidance, worker mount examples, concurrency boundaries, and container-specific upgrade instructions.

### Changed
- Build and verify container dependencies from `uv.lock`, attach OCI release metadata, and scan the exact release image before publishing it to GHCR.

## [0.7.0] - 2026-08-19

### Added
- Optional direct Gemini and OpenRouter adapters behind an explicit `galdr inner-ear` command for generating validated, provenance-bound audio witness packets without changing Galdr's local default workflow.
- Preview support for dense `galdr.hearing_stream.v0` audio-model witnesses, including a frozen JSON Schema, strict validation, compact prompt rendering, and exact witness provenance.
- Standalone Meaning and Structure writing contracts so those lenses can follow their own evidence and form rules without inheriting chronological Arc prose.

### Changed
- Kept the Inner Ear prompt and packet contract provider-neutral while removing private batch/release assumptions from the public workflow.
- Tightened lens-specific length, lyric-quotation, ending, vocabulary, and evidence-use guidance for more distinct public listening documents.
- Raised the platform downloader dependency floor to `2026.7.4` for extraction reliability.

### Fixed
- Enforced the published Inner Ear packet shape during local validation instead of accepting incomplete hinge and provenance objects.
- Bounded Gemini file processing and surfaced temporary-upload cleanup failures instead of allowing silent hangs or silent retention.

## [0.6.1] - 2026-07-13

### Added
- Structured song-context evidence support for carrying track-specific public context, source caveats, and lens spines into ARC assembly.

### Removed
- `galdr compare` CLI command, `compare.py` helpers, and the compare-two-tracks notebook. Cross-track comparison is no longer a product surface; the one-track loop is fetch → listen → assemble/packet.
- Legacy `body_lock_*` event-rank parachute in ARC assembly. New streams emit `motor_capture_*` only.
- Checked-in standalone listening example docs. The README now links to published examples on Sellemain Listen instead.

### Changed
- Renamed newly emitted stream events from `body_lock_arrives` / `body_lock_recedes` to `motor_capture_arrives` / `motor_capture_recedes`.
- Renamed the ARC prompt-family `dancefloor` lens to `dance` and removed the old `dancefloor` / `arc-dancefloor` aliases from post-0.6 main.
- Tightened Structure, Meaning, and temporal ARC prompt guidance for compact section anatomy, direct lyric meaning, and clearer chronological evidence.
- Demoted `galdr catalog` wording to local analysis-index / operator tooling, not a primary product loop.

### Fixed
- Handled `cueRange` lyric payloads when extracting provider-timed lyrics.
- Preferred manual English subtitles before translated auto-caption fallbacks.

## [0.6.0] - 2026-07-10

### Added
- ARC prompt-family assembly with reusable lenses for `default`, `sound`, `dancefloor`, `structure`, `meaning`, `lyrics-study`, `classical`, and `ritual` readings.
- Lens aliases such as `arc-sound`, `arc-dancefloor`, and `arc-meaning` for compact prompt assembly.
- Section-arc events and packet integration so reset points, section motion, and terminal boundaries can be carried into agent-facing evidence.
- Added provider-timed lyric support, with provider timing kept separate from captions and unverified lyric text.
- Classical/instrumental listening examples for Philip Glass, Samuel Barber, and Tchaikovsky.

### Changed
- Tightened ARC prompt guidance around lyric timing, source leakage, body-language vocabulary, and terminal silence interpretation.
- Refined public-facing prompt lenses: `sound` now emphasizes physical shape and pressure, `meaning` keeps human situation grounded in sound, `ritual` uses explicit weak-fit boundaries, and `classical` avoids forcing song-form logic onto large-form music.
- Refreshed public listening examples with lower lyric-quote exposure and clearer public prose.
- Neutralized general docs so named copyrighted-work examples are limited to standalone listening write-ups.
- Clarified that the PyPI wheel contains the runtime CLI/library and bundled prompt templates, while the OpenClaw skill is distributed separately through ClawHub.

### Fixed
- Removed old body-lock/mass-lock wording from ARC family prompt output in favor of public-safe motor-capture language.
- Stopped ARC prompts from encouraging generated prose to expose source mechanics or model-facing assembly instructions.

## [0.5.2] - 2026-06-23

### Added
- Perception runs now write `*_listener_state.png` and `*_surface_evidence.png` so the newer listener-state and surface evidence metrics are visible to humans, not only available in JSON and assembled prompts.
- Perception runs also write `*_reading_map.png`, a compact human-review plot combining a mel spectrogram, surface-balance band, and selected listener-state metric strips.
- `galdr listen` now writes a self-contained `index.html` plot contact sheet for the generated PNG visualizations.

### Changed
- The generated plot contact sheet now uses dark styling and a single-column layout for easier local review.
- ARC prompt guidance now separates uncertain lyric timing from musical chronology more clearly and removes the model-facing `galdr assemble` preamble from assembled prompts.

## [0.5.0] - 2026-06-18

### Added
- Surface evidence now includes local sensory cues for surface motion, punch, band weights, and brightness tilt.
- Listener-state tuning for surface restraint, pressure pivots, and ARC transition-map drafting.
- A listening-test workflow document for proving perception metric changes with before/after evidence.

### Changed
- Renamed listener texture fields to surface terminology: `texture` → `surface_balance`, `texture_evidence` → `surface_evidence`.
- Updated bundled agent metric references to read surface balance/evidence instead of the retired texture field name.
- Tuned ARC prompt behavior for listener-first lyric handling, natural prose scale, and hidden transition-map planning.
- Updated OpenClaw skill install examples to the current `openclaw skills install galdr` command.

## [0.4.2] - 2026-06-07

### Added
- Timed caption cue parsing with conservative lyric-evidence confidence metadata.
- Pressure pivot arc labels for short peak-release and rebound transitions.

### Changed
- Simplified the public README and installation/getting-started flow, with selected public listening examples and a link to the larger published listen archive.
- Dense, high-contrast ARC traces now cap prompt-facing detail selection at standard scale when raw detail would over-segment the experience.

### Fixed
- ARC scale coalescing now preserves terminal silence/emptying boundaries.

## [0.4.1] - 2026-05-29

### Added
- Evidence packet generation for analyzed tracks, including subject metadata, artifacts, observations, timeline entries, sources, collections, and warnings for agent-facing workflows.
- Artist-aware song context plumbing so fetched context can preserve stronger performer/title identity through analysis and assembly.
- Section boundary report helpers for ranking reset candidates and reading wrapped listener-state stream payloads.

### Fixed
- Genius lyric lookup now rejects translation and romanization pages when resolving source lyrics.

## [0.4.0] - 2026-05-16

### Added
- ARC stream helpers, assembled ARC structure summaries, prose archetypes, and `galdr compare` ARC span output for listener-state comparisons.
- Multiscale ARC pattern selection so over-segmented traces can be read at detail, standard, or macro scale instead of treating every micro-turn as a structural boundary.
- Boundary candidate detection for long-form uploads, including chapter-alignment helpers and optional non-silent reset-point detection for regime changes without gaps.
- Versioned provenance metadata for generated stream artifacts, plus cache/stale-artifact helpers and CLI diagnostics for checking catalog state.
- Public listening example/discovery links and OpenClaw/ClawHub install documentation.

### Changed
- ARC is now the default agent-facing galdr workflow in the bundled skill documentation.
- Wikipedia context fetching now prefers music-qualified artist pages and scores multiple search candidates before using context in prompts.
- Genius lyric extraction now removes scraper CTA/UI residue and records match-confidence metadata in fetched context.

### Fixed
- Legacy ARC stream adaptation no longer treats missing silence fields as fully silent, restoring span detection for older analysis artifacts.
- Songleikr/Ulvetime public documentation attribution and filename normalization.

## [0.3.0] - 2026-05-14

### Added
- Local stream listener-state metrics for body capture vs body comfort, groove comfort, accent phase drift, expectation debt, release force, section gravity, and surface density.
- Metric tension reporting for stable pulses pressured by competing metric grids, with conservative low-confidence handling for weak pulse evidence.
- Advisory perceptual salience guide in assembled prompts, now factorized into primary/secondary contracts, primitive force axes, prose hints, headline forces, supporting forces, technical underlayers, low-confidence metrics, and conflict notes without hiding raw evidence. Weight-led lock language now prefers `mass lock` over blunt heavy-lock wording.
- Documentation for stream-first listener-state interpretation, the new local metrics, and the salience guide.

### Changed
- Shortened public metric field/display names (`attention`, `pattern`, `pulse`, `body`, `weight`, `pressure`, `texture`, `chroma_motion`, `pitch_grid`, `foreground_line`) and promoted `metric_vocabulary.py` into the canonical glossary layer for agent and human interpretation.
- Assembled prompts now include compact metric glossary lines with definitions, evidence, and caveats so downstream LLMs read short metric names in context.

## [0.2.2] - 2026-05-08

### Added
- Public listening examples for long-form instrumental and ritual/vocal material.
- README links for the new classical and ritual listening examples.

### Changed
- Polished example prose for public release, with source/performance context and less release-note framing.
- Bumped the bundled OpenClaw skill metadata to 0.2.2 for ClawHub/package consumers.

## [0.2.1] - 2026-05-07

### Added
- Python API helpers for listening, assembling, fetching, and DataFrame-oriented catalog exploration.
- Notebook and script examples for agent and application integration.
- Tempo profile validation with candidate tempos, confidence scoring, ambiguity flags, and windowed cross-checks.
- LUFS-based loudness and pressure/pressure analysis using `pyloudnorm`.
- Perception stream fields for loudness, LUFS pressure delta, pressure state, and loudness-aware silence.
- Perception-first roadmap and listening-test templates for future metric validation.
- GitHub issue templates for bug reports and usage questions.
- Public support/contact guidance in the README.

### Changed
- Pressure and assembled prose now describe pressure/build/release/sustain instead of raw loudness jargon.
- Package author email now uses the public galdr alias at `galdr@sellemain.com`.
- Security policy now reflects the current supported release line and fallback contact path.
- Agent skill packaging now uses `galdr-skill/galdr/SKILL.md` as the canonical distributable skill, with `docs/AGENT-CLI-REFERENCE.md` as the no-frontmatter CLI reference.

## [0.2.0] - 2026-04-29

### Added
- `galdr doctor` reports local media-download diagnostics, including the active Python executable, downloader helpers, ffmpeg/ffprobe, JavaScript runtimes, and impersonation targets.

### Changed
- Agent skill install examples now use the current PyPI package instead of a stale pinned version.
- `src/galdr/SKILL.md` is now declared as package data for built distributions.
- Platform downloads now invoke the downloader through galdr's current Python environment instead of a PATH binary.
- The platform downloader now installs its default and `curl-cffi` extras with a current stable version floor for better reliability.
- Platform downloads now retry once with remote EJS components when challenge solving fails.
- `galdr update-deps` now upgrades the platform downloader in galdr's current Python environment and prints component versions after success.

### Fixed
- Null-signal detection now runs even when `galdr listen` skips the `report` module, preventing degenerate output from `--only perceive` and similar narrow runs.
- Caption/subtitle failures no longer abort successful audio downloads.

## [0.1.9] - 2026-04-28

### Changed
- Source install docs and CI now use the no-lockfile library workflow (`uv sync`) instead of assuming a committed `uv.lock`.
- CI now runs the default non-slow test suite and lints tests as well as source.

### Fixed
- `galdr listen` now stops after null-signal detection instead of running the remaining modules and writing degenerate analysis files.
- `galdr frames --url` now reuses the strict source-URL allowlist and downloader runtime setup from `fetch`.
- `galdr assemble` now errors on completely unknown slugs and reports missing structural analysis instead of emitting zero-valued metrics for context-only tracks.

## [0.1.8] - 2026-04-23

### Added
- Real `analyze` alias for `listen`, so `galdr analyze` works instead of failing as an invalid command

### Changed
- README and getting-started docs now make the second-by-second, stream-first workflow explicit for human and AI operators
- `listen --help` now states the broader local audio-format support instead of implying WAV-only input
- SKILL docs and packaged `galdr.skill` now make install provenance explicit and treat external model piping as optional, review-first behavior


## [0.1.7] - 2026-04-22

### Added
- Public example listening doc added under `docs/`.

### Changed
- CI now installs and runs through `uv` with locked dependencies to match the documented repo workflow
- `galdr update-deps` now upgrades the platform downloader in the current Python environment instead of using a user-level fallback that could drift from the repo env
- README example links now point to two public listening docs instead of one

## [0.1.6] - 2026-04-03

### Added
- `galdr update-deps`: command to update platform-download and other dependencies in place
- Active-frame silence stats in perception summary: `silence_pct`, `active_duration_sec`, `silent_duration_sec`, `mean_attention_active`, `mean_pattern_active`, `attention_range_active` — when silence exceeds 10%, catalog ranking uses active-frame stats instead of whole-track means
- Null signal guard: tracks with RMS below threshold exit early with `{null_signal: true}`, no files written, not indexed — prevents degenerate inputs from polluting catalog
- `pythonpath = ["src"]` in pytest config for correct src-layout test isolation

### Fixed
- Subprocess timeouts added throughout to prevent hung calls
- JS runtime path detected dynamically instead of hardcoded `/usr/bin/node`
- Platform downloader version floor tightened to 2026.1.0 for compatibility
- VTT filename detection made dynamic across downloader versions
- `pattern_break_counts`, frame semantics, and unified return shapes across DSP/IO separation

### Changed
- Repository canonical source moved from `sm/music-experience` to `sm/galdr` on GitLab

## [0.1.3] - 2026-03-27

### Added
- Security: input validation for source URLs and slugs in `fetch.py`
- Security: SECURITY.md with private vulnerability reporting policy

### Changed
- CI: pin GitHub Actions to commit SHAs (supply chain hardening)
- Docs: `galdr-skill/` directory explained in README; agent integration section clarified

### Removed
- `requirements.lock` removed from version control (not used by CI; confusing for library consumers)

## [0.1.2] - 2026-03-22

### Added
- `galdr fetch`: auto-derive slug, artist, and title from source metadata — `--name`/`--artist`/`--title` now optional when a URL is provided

### Fixed
- pytest runs fast by default (`-m 'not slow'` in `pyproject.toml`); slow functional tests still accessible via `pytest -m slow`
- `hz_to_cents` zero-input sentinel corrected from `0.0` to `math.inf`

## [0.1.1] - 2026-03-21

### Added
- `--version` / `-V` flag added to CLI

### Fixed
- Quote source URLs in all shell examples (zsh glob expansion fix)
- Platform downloader added to `install_requires` (was missing; broke `galdr fetch` on clean installs)
- Documented `--no-download` and explicit `--artist`/`--title` fallback for blocked audio downloads

## [0.1.0] - 2026-03-20

### Added
- Initial release of galdr
- Perception stream: attention, pattern, pressure, hp_balance metrics
- Audio analysis: tempo, beat regularity, energy arc, silence detection
- Harmony analysis: temperament alignment, HP balance, tonal center
- Melody analysis: pitch contour, melodic range, phrase structure
- Overtone analysis: harmonic series matching, spectral purity
- Catalog: persistent track comparison across sessions
- CLI: `galdr listen`, `galdr catalog`, `galdr compare`
- `galdr assemble` — build model prompts from analysis data with mode/template control
- `galdr fetch` — download audio and context from a source URL with optional auto-analysis
- `galdr frames` — extract and describe video frames at structural moments
- SKILL.md for AI agent integration
