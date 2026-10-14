#!/usr/bin/env python3
"""galdr CLI — unified entry point for music analysis.

Usage:
    galdr listen <audio_file> [--name NAME] [--analysis-dir DIR] [--skip MODULES] [--only MODULES] [--no-catalog] [--catalog-dir DIR]
    galdr catalog [--catalog-dir DIR] [--analysis-dir DIR] [--rebuild] [--track NAME]
"""

import argparse
import html
import json
import math
import os
import re
import shutil
import stat
import sys
import tempfile
import time
import traceback
from pathlib import Path

_SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+$")
YT_DLP_UPGRADE_SPEC = "yt-dlp[default,curl-cffi]"


def _surface_balance_display(report):
    """Keep legacy fraction distinct when no energy proves a signed balance."""
    signed = report.get("surface_balance_signed")
    if signed is not None:
        return str(signed)

    fraction = report.get("surface_balance")
    if fraction is None:
        return "?"
    harmonic = report.get("harmonic_weight")
    percussive = report.get("percussive_weight")
    if (
        harmonic is not None
        and percussive is not None
        and math.isfinite(harmonic)
        and math.isfinite(percussive)
        and harmonic >= 0
        and percussive >= 0
        and harmonic + percussive > 0
    ):
        return f"{(percussive - harmonic) / (harmonic + percussive):.3f} (from legacy weights)"
    return f"unavailable (legacy percussive fraction: {fraction:.3f}; energy not established)"


def _ensure_cache_dirs() -> None:
    """Keep runtime caches out of /tmp unless the caller chose otherwise."""
    cache_root = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "galdr"
    for env_name, child in (("NUMBA_CACHE_DIR", "numba"), ("UV_CACHE_DIR", "uv")):
        if env_name in os.environ:
            continue
        cache_dir = cache_root / child
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            os.environ[env_name] = str(cache_dir)
        except OSError:
            fallback = Path(tempfile.gettempdir()) / "galdr" / child
            fallback.mkdir(parents=True, exist_ok=True)
            os.environ[env_name] = str(fallback)


def _validate_slug(slug: str) -> str:
    """Reject slugs that could escape the analysis directory."""
    if not _SLUG_RE.match(slug):
        raise ValueError(
            f"Invalid slug {slug!r}. Slugs may only contain letters, digits, "
            "dots, hyphens, and underscores."
        )
    parts = slug.replace("\\", "/").split("/")
    if any(p in (".", "..") or p == "" for p in parts):
        raise ValueError(f"Invalid slug: {slug!r}")
    return slug


def _path_default(env_name: str, fallback: str) -> str:
    """Return a CLI path default with an optional environment override."""
    return os.environ.get(env_name, fallback)


def _promote_analysis_dir(staging_dir: Path, output_dir: Path) -> None:
    """Promote a complete staged analysis while preserving any prior result."""
    backup_dir = staging_dir.with_name(f"{staging_dir.name}.previous")
    had_previous = output_dir.exists()
    if had_previous:
        output_dir.rename(backup_dir)
    try:
        staging_dir.rename(output_dir)
    except BaseException:
        if had_previous and backup_dir.exists() and not output_dir.exists():
            backup_dir.rename(output_dir)
        raise
    if had_previous:
        shutil.rmtree(backup_dir)


def _stage_durable_context(output_dir: Path, staging_dir: Path) -> None:
    """Carry only fetched/annotated context into a successful reanalysis.

    context.json is opaque durable input (including frame annotations), not a
    generated analysis artifact. Copy bytes before promotion so any read/write
    error leaves the previous track directory and completion marker intact.
    """
    context_path = output_dir / "context.json"
    try:
        mode = context_path.lstat().st_mode
    except FileNotFoundError:
        return
    if not stat.S_ISREG(mode):
        raise ValueError(f"Refusing non-regular context file: {context_path}")
    with os.fdopen(
        os.open(
            context_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
        ),
        "rb",
    ) as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError(f"Refusing non-regular context file: {context_path}")
        with (staging_dir / "context.json").open("wb") as destination:
            shutil.copyfileobj(source, destination)


_module_failed = False


def run_module(name, func, *args, **kwargs):
    """Run a module with timing and error handling."""
    global _module_failed
    print(f"\n{'=' * 60}")
    print(f"  MODULE: {name}")
    print(f"{'=' * 60}")
    start = time.time()
    try:
        result = func(*args, **kwargs)
        elapsed = time.time() - start
        print(f"  + {name} complete ({elapsed:.1f}s)")
        return result
    except Exception as e:
        elapsed = time.time() - start
        print(f"  x {name} failed ({elapsed:.1f}s): {e}")
        import traceback

        traceback.print_exc()
        _module_failed = True
        return None


def _print_null_signal_summary(track_name, total_start, result):
    """Print the standard early-exit summary for null or near-silent audio."""
    total_elapsed = time.time() - total_start
    print(f"\n{'#' * 60}")
    print(f"  SUMMARY: {track_name} ({total_elapsed:.1f}s total)")
    print(f"{'#' * 60}\n")
    print("  Null or near-silent audio detected; remaining modules skipped.")
    print(f"  RMS: {result.get('rms', '?')}")
    print("  No analysis files written and catalog indexing skipped.")
    print()


def _write_plot_index(output_dir: str | Path, track_name: str) -> Path | None:
    """Write a tiny local contact sheet for PNG artifacts in one analysis directory."""
    out = Path(output_dir)
    pngs = sorted(out.glob(f"{track_name}_*.png"))
    if not pngs:
        return None

    cards = []
    for path in pngs:
        name = html.escape(path.name)
        cards.append(
            f'<figure><a href="{name}"><img src="{name}" alt="{name}"></a>'
            f"<figcaption>{name}</figcaption></figure>"
        )

    title = html.escape(f"{track_name} plot index")
    body = "\n".join(cards)
    index_path = out / "index.html"
    index_path.write_text(
        f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ color-scheme: dark; }}
body {{
  font: 14px/1.4 system-ui, sans-serif;
  margin: 24px;
  background: #0d1117;
  color: #e6edf3;
}}
h1 {{ font-size: 22px; margin: 0 0 18px; }}
.grid {{ display: grid; grid-template-columns: minmax(0, 1fr); gap: 18px; }}
figure {{
  margin: 0;
  padding: 10px;
  background: #161b22;
  border: 1px solid #30363d;
  border-radius: 6px;
}}
img {{ display: block; width: 100%; height: auto; background: #010409; }}
figcaption {{ margin-top: 8px; color: #9da7b3; overflow-wrap: anywhere; }}
a {{ color: inherit; }}
</style>
</head>
<body>
<h1>{title}</h1>
<div class="grid">
{body}
</div>
</body>
</html>
""",
        encoding="utf-8",
    )
    return index_path


def cmd_listen(args):
    """Run analysis in a sibling staging directory, then promote it on success."""
    audio_path = args.audio
    if not Path(audio_path).exists():
        print(f"Error: {audio_path} not found")
        sys.exit(1)

    track_name = _validate_slug(args.name or Path(audio_path).stem)
    analysis_root = Path(args.analysis_dir)
    analysis_root.mkdir(parents=True, exist_ok=True)
    output_dir = analysis_root / track_name
    staging_dir = Path(tempfile.mkdtemp(prefix=f".{track_name}.tmp-", dir=analysis_root))

    try:
        results = _run_listen(args, track_name, staging_dir, output_dir)
        if not results:
            return
        _stage_durable_context(output_dir, staging_dir)
        completion_path = staging_dir / "galdr-complete.json"
        completion_path.write_text(
            json.dumps(
                {
                    "status": "complete",
                    "track": track_name,
                    "modules": list(results),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        _promote_analysis_dir(staging_dir, output_dir)
    finally:
        if staging_dir.exists():
            shutil.rmtree(staging_dir)


def _run_listen(args, track_name: str, staging_dir: Path, output_dir: Path):
    """Run the analysis modules into a private staging directory."""
    from .analyze import analyze_track, detect_null_signal
    from .audio_context import load_audio_context
    from .perceive import generate_perception_stream
    from .harmony import analyze_harmony
    from .melody import analyze_melody
    from .overtone import analyze_overtones
    from .catalog import CatalogState

    global _module_failed
    _module_failed = False
    audio_path = args.audio
    staged_output_dir = str(staging_dir)

    # Determine which modules to run
    all_modules = ["report", "perceive", "harmony", "melody", "overtone"]
    valid_modules = set(all_modules)
    if args.only:
        requested = [m.strip() for m in args.only.split(",")]
        invalid = [m for m in requested if m not in valid_modules]
        if invalid:
            print(f"Error: unknown module(s) in --only: {', '.join(invalid)}")
            print(f"  Valid modules: {', '.join(sorted(valid_modules))}")
            sys.exit(1)
        modules = requested
    elif args.skip:
        skip_requested = {m.strip() for m in args.skip.split(",")}
        invalid = [m for m in skip_requested if m not in valid_modules]
        if invalid:
            print(f"Error: unknown module(s) in --skip: {', '.join(invalid)}")
            print(f"  Valid modules: {', '.join(sorted(valid_modules))}")
            sys.exit(1)
        modules = [m for m in all_modules if m not in skip_requested]
    else:
        modules = all_modules

    print(f"\n{'#' * 60}")
    print(f"  LISTENING TO: {track_name}")
    print(f"  Audio: {audio_path}")
    print(f"  Output: {output_dir}")
    print(f"  Modules: {', '.join(modules)}")
    print(f"{'#' * 60}")

    total_start = time.time()
    results = {}

    print("  Loading audio once for this listen run...")
    try:
        audio = load_audio_context(audio_path)
    except Exception as e:
        print(f"Error: audio load failed: {e}")
        if os.environ.get("GALDR_DEBUG"):
            traceback.print_exc()
        sys.exit(1)
    print(f"  Duration: {audio.duration:.1f}s, Sample rate: {audio.sr}")

    if "report" not in modules:
        try:
            result = detect_null_signal(audio_path, track_name, audio=audio)
        except Exception as e:
            print(f"Error: null-signal check failed: {e}")
            sys.exit(1)
        if result:
            _print_null_signal_summary(track_name, total_start, result)
            return

    if "report" in modules:
        result = run_module(
            "Audio Analysis", analyze_track, audio_path, staged_output_dir, track_name, audio=audio
        )
        if result:
            results["report"] = result
            if result.get("null_signal"):
                _print_null_signal_summary(track_name, total_start, result)
                return

    if "perceive" in modules:
        result = run_module(
            "Perception",
            generate_perception_stream,
            audio_path,
            staged_output_dir,
            track_name,
            args.hop_sec,
            audio=audio,
        )
        if result:
            results["perception"] = result

    if "harmony" in modules:
        result = run_module(
            "Harmony", analyze_harmony, audio_path, staged_output_dir, track_name, audio=audio
        )
        if result:
            results["harmony"] = result

    if "melody" in modules:
        result = run_module(
            "Melody", analyze_melody, audio_path, staged_output_dir, track_name, audio=audio
        )
        if result:
            results["melody"] = result

    if "overtone" in modules:
        result = run_module(
            "Overtone", analyze_overtones, audio_path, staged_output_dir, track_name, audio=audio
        )
        if result:
            results["overtone"] = result

    try:
        plot_index = _write_plot_index(staging_dir, track_name)
        if plot_index:
            print(f"  Plot index saved: {output_dir / plot_index.name}")
    except Exception as e:
        print(f"  Plot index failed: {e}")

    # Catalog indexing
    if not args.no_catalog and results and not _module_failed:
        print(f"\n{'=' * 60}")
        print(f"  CATALOG INDEXING")
        print(f"{'=' * 60}")
        try:
            catalog = CatalogState(args.analysis_dir, catalog_dir=args.catalog_dir)
            catalog.load()
            catalog.index_track(
                track_name,
                perception=results.get("perception"),
                harmony=results.get("harmony"),
                melody=results.get("melody"),
                overtone=results.get("overtone"),
                report=results.get("report"),
            )
            catalog.save()

            card = catalog.summary_card(track_name)
            print(f"\n{card}")
        except Exception as e:
            print(f"  Catalog indexing failed: {e}")

    # Unified summary
    total_elapsed = time.time() - total_start
    print(f"\n{'#' * 60}")
    print(f"  SUMMARY: {track_name} ({total_elapsed:.1f}s total)")
    print(f"{'#' * 60}\n")

    if "report" in results:
        r = results["report"]
        surface_display = _surface_balance_display(r)
        print(
            f"  Duration: {r.get('duration_seconds', '?')}s | "
            f"Felt pulse: {r.get('felt_pulse_bpm', '?')} BPM | "
            f"Pulse: {r.get('pulse', '?')} | "
            f"Body: {r.get('body', '?')} "
            f"({r.get('body_state', '?')}) | "
            f"Weight: {r.get('weight', '?')} "
            f"({r.get('weight_state', '?')}) | "
            f"Surface balance (-harmonic/+percussive): {surface_display}"
        )

    if "perception" in results:
        s = results["perception"].get("summary", results["perception"])
        print(
            f"  Attention: {s.get('mean_attention', '?')} | "
            f"Pattern: {s.get('mean_pattern', '?')} | "
            f"Silence: {s.get('total_silence_sec', '?')}s | "
            f"Pattern Breaks: {s.get('pattern_break_count', '?')}"
        )
        print(
            f"  Pressure: +{s.get('pressure_building_pct', '?')}% / "
            f"-{s.get('pressure_releasing_pct', '?')}% / "
            f"={s.get('pressure_sustaining_pct', '?')}%"
        )

    if "harmony" in results:
        h = results["harmony"]
        print(
            f"  Harmonic pull: {h.get('mean_harmonic_pull', '?')} | "
            f"Tonal anchor: {h.get('mean_tonal_anchor', '?')} | "
            f"Chroma motion: {h.get('mean_chroma_motion', '?')} "
            f"({'absolute cosine distance' if h.get('chroma_motion_semantics') == 'absolute_cosine_distance_v1' else 'legacy relative scale'})"
        )

    if "melody" in results:
        m = results["melody"]
        print(
            f"  Foreground line: {m.get('mean_foreground_line', '?')} "
            "(pitch-tracking support, not a vocal claim)"
        )

    if "overtone" in results:
        o = results["overtone"]
        print(
            f"  Resonance evidence: fit {o.get('mean_overtone_fit', '?')} | "
            f"upper-partial density {o.get('mean_overtone_density', '?')} | "
            f"roughness evidence {o.get('mean_inharmonicity', '?')} cents"
        )

    if "layers" in results:
        layers = results["layers"]
        cp = layers.get("carrier_pct", {})
        print(
            f"  Layers: harmonic={cp.get('harmonic', '?')}% | "
            f"percussive={cp.get('percussive', '?')}% | "
            f"both={cp.get('both', '?')}% | "
            f"neither={cp.get('neither', '?')}%"
        )

    print(f"\n  Analysis files: {output_dir}/")
    print(f"  Total time: {total_elapsed:.1f}s")
    print()

    if _module_failed:
        sys.exit(1)
    return results


def cmd_cache(args):
    """Inspect or repair galdr analysis cache state."""
    import json
    from .stale import artifact_state, regenerate_if_stale

    if args.reprocess:
        state = regenerate_if_stale(
            _validate_slug(args.slug),
            analysis_dir=args.analysis_dir,
            hop_sec=args.hop_sec,
            allow_download=not args.no_download,
        )
    else:
        state = artifact_state(_validate_slug(args.slug), args.analysis_dir)
    print(json.dumps(state, indent=2))


def cmd_fetch(args):
    """Download audio + context for a track."""
    from pathlib import Path
    from .fetch import fetch_track, get_youtube_metadata, slugify, derive_artist_title

    analysis_dir = Path(args.analysis_dir)
    audio_dir = Path(args.audio_dir)

    # Auto-derive slug / artist / title from YouTube metadata when not provided
    name = getattr(args, "name", None)
    artist = getattr(args, "artist", None)
    title = getattr(args, "title", None)

    if args.url and (not name or not artist or not title):
        print(f"[fetch] Fetching metadata from YouTube...")
        try:
            meta = get_youtube_metadata(
                args.url,
                cookies_from_browser=getattr(args, "cookies_from_browser", None),
            )
            derived_artist, derived_title = derive_artist_title(meta["title"], meta["uploader"])
            if not artist:
                artist = derived_artist
            if not title:
                title = derived_title
            if not name:
                name = slugify(f"{artist}-{title}")
            print(f"[fetch] Artist : {artist}")
            print(f"[fetch] Title  : {title}")
            print(f"[fetch] Slug   : {name}")
        except Exception as e:
            print(f"[fetch] Metadata fetch failed: {e}")
            print("[fetch] Pass --name, --artist, --title explicitly to continue.")
            sys.exit(1)

    if not name or not artist or not title:
        print("[fetch] Error: --name, --artist, and --title are required when no URL is given.")
        sys.exit(1)

    slug = _validate_slug(name)

    fetch_track(
        slug=slug,
        artist=artist,
        title=title,
        analysis_dir=analysis_dir,
        audio_dir=audio_dir,
        url=args.url,
        skip_download=args.no_download,
        skip_wikipedia=args.no_wikipedia,
        skip_lyrics=args.no_lyrics,
        wiki_artist=getattr(args, "wiki_artist", None),
        wiki_song=getattr(args, "wiki_song", None),
        censor=args.censor,
        cookies_from_browser=getattr(args, "cookies_from_browser", None),
    )

    if args.analyze and not args.no_download:
        audio_path = audio_dir / f"{slug}.mp3"
        if audio_path.exists():
            listen_args = type(
                "args",
                (),
                {
                    "audio": str(audio_path),
                    "name": slug,
                    "analysis_dir": args.analysis_dir,
                    "skip": None,
                    "only": None,
                    "no_catalog": False,
                    "catalog_dir": None,
                    "hop_sec": args.hop_sec,
                },
            )()
            cmd_listen(listen_args)
        else:
            print(
                f"[fetch] Error: audio not found at {audio_path}; cannot run galdr analysis.",
                file=sys.stderr,
            )
            sys.exit(1)

    # Always print the slug at the end so users know what to pass to assemble
    print(f"\n{'─' * 50}")
    print(f"  Slug   : {slug}")
    print(f"  Next   : galdr assemble {slug} --template arc --mode full")
    print(f"{'─' * 50}\n")


def _write_assembly_outputs(outputs):
    """Stage every requested document before publishing either one."""
    targets = [Path(path) for path, _ in outputs]
    if len({path.resolve() for path in targets}) != len(targets):
        raise ValueError("prompt and provenance outputs must be different paths")
    # A symlink must not be silently replaced (or followed to an unintended target).
    if any(target.is_symlink() for target in targets):
        raise ValueError("assembly output symlinks are not supported")
    staged = []
    backups = {}
    published = []
    retained_backups = set()
    try:
        for target, content in outputs:
            target = Path(target)
            fd, name = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
            staged.append((target, Path(name)))
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(content)
            if target.exists():
                os.chmod(name, stat.S_IMODE(target.stat().st_mode))
        for target, _ in staged:
            if target.exists():
                fd, name = tempfile.mkstemp(prefix=f".{target.name}.backup.", dir=target.parent)
                os.close(fd)
                backup = Path(name)
                backups[target] = backup
                shutil.copy2(target, backup)
        for target, temporary in staged:
            os.replace(temporary, target)
            published.append(target)
    except Exception:
        for target in reversed(published):
            backup = backups.get(target)
            try:
                if backup and backup.exists():
                    os.replace(backup, target)
                else:
                    target.unlink(missing_ok=True)
            except OSError as rollback_error:
                if backup and backup.exists():
                    retained_backups.add(backup)
                    print(
                        f"Rollback incomplete for {target}; recovery backup retained at {backup}: "
                        f"{rollback_error}",
                        file=sys.stderr,
                    )
                else:
                    print(f"Rollback incomplete for {target}: {rollback_error}", file=sys.stderr)
        raise
    finally:
        for _, temporary in staged:
            temporary.unlink(missing_ok=True)
        for backup in backups.values():
            if backup not in retained_backups:
                backup.unlink(missing_ok=True)


def cmd_assemble(args):
    """Assemble a model prompt from context + galdr analysis data."""
    from pathlib import Path
    import json
    from .assemble import assemble_prompt_from_disk
    from .witness import assembly_provenance

    analysis_dir = Path(args.analysis_dir)
    docs_dir = analysis_dir.parent / "docs"
    template = args.template
    if args.lens and template == "none":
        template = "arc-family"

    witness_packet = None
    if args.witness_packet:
        try:
            witness_packet = json.loads(Path(args.witness_packet).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"Error: could not load witness packet: {exc}", file=sys.stderr)
            sys.exit(1)

    vocal_timing_packet = None
    if args.vocal_timing_packet:
        try:
            vocal_timing_packet = json.loads(
                Path(args.vocal_timing_packet).read_text(encoding="utf-8")
            )
        except (OSError, json.JSONDecodeError) as exc:
            print(f"Error: could not load vocal timing packet: {exc}", file=sys.stderr)
            sys.exit(1)

    try:
        binding = {}
        prompt = assemble_prompt_from_disk(
            slug=_validate_slug(args.slug),
            analysis_dir=analysis_dir,
            mode=args.mode,
            template=template,
            docs_dir=docs_dir if docs_dir.exists() else None,
            lens=args.lens,
            witness_packet=witness_packet,
            vocal_timing_packet=vocal_timing_packet,
            binding_out=binding,
        )
        included_witness = witness_packet if binding else None
        outputs = []
        if args.output:
            outputs.append((args.output, prompt))
        if args.provenance_output:
            provenance = assembly_provenance(
                included_witness, vocal_timing_packet, binding=binding or None
            )
            outputs.append((args.provenance_output, json.dumps(provenance, indent=2) + "\n"))
        _write_assembly_outputs(outputs)
        if args.output:
            print(f"[assemble] Prompt written to {args.output}", file=sys.stderr)
        else:
            print(prompt)
        if args.provenance_output:
            print(f"[assemble] Provenance written to {args.provenance_output}", file=sys.stderr)
    except (ValueError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_inner_ear(args):
    """Generate an optional model-audio witness packet."""
    import json

    from .inner_ear import (
        DEFAULT_GEMINI_MODEL,
        DEFAULT_OPENROUTER_MODEL,
        generate_gemini_witness,
        generate_openrouter_witness,
    )

    output_path = Path(args.output)
    if output_path.exists() and not args.force:
        print(f"Error: {output_path} already exists; use --force to replace it", file=sys.stderr)
        sys.exit(1)
    try:
        generator = (
            generate_openrouter_witness
            if args.provider == "openrouter"
            else generate_gemini_witness
        )
        packet = generator(
            slug=_validate_slug(args.slug),
            audio_path=args.audio,
            model=args.model
            or (
                DEFAULT_OPENROUTER_MODEL if args.provider == "openrouter" else DEFAULT_GEMINI_MODEL
            ),
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(packet, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"[inner-ear] Witness packet written to {output_path}", file=sys.stderr)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


def cmd_packet(args):
    """Build a generic evidence packet from analysis + context data."""
    import json
    from pathlib import Path
    from .packet import build_packet_from_disk

    packet = build_packet_from_disk(_validate_slug(args.slug), args.analysis_dir)
    rendered = json.dumps(packet, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
        print(f"[packet] Evidence packet written to {args.output}", file=sys.stderr)
    else:
        print(rendered)


def cmd_frames(args):
    """Extract and describe video frames (target count, event-anchored + coverage)."""
    from pathlib import Path
    from .frames import extract_visual_moments

    if args.target <= 0:
        print(f"Error: --target must be > 0, got {args.target}", file=sys.stderr)
        sys.exit(1)
    if args.anchor_ratio < 0 or args.anchor_ratio > 1:
        print(
            f"Error: --anchor-ratio must be between 0 and 1, got {args.anchor_ratio}",
            file=sys.stderr,
        )
        sys.exit(1)

    analysis_dir = Path(args.analysis_dir)
    video_dir = Path(args.video_dir) if args.video_dir else None
    video_path = Path(args.video) if args.video else None

    try:
        results = extract_visual_moments(
            slug=_validate_slug(args.slug),
            analysis_dir=analysis_dir,
            video_path=video_path,
            video_dir=video_dir,
            url=args.url,
            target=args.target,
            anchor_ratio=args.anchor_ratio,
            dry_run=args.dry_run,
        )
        if args.dry_run:
            print(f"\n[dry-run] {len(results)} frames planned. Pass a video or --url to run.")
    except (FileNotFoundError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def cmd_catalog(args):
    """Show or rebuild catalog state."""
    from .catalog import CatalogState

    catalog = CatalogState(args.analysis_dir, catalog_dir=args.catalog_dir)

    if args.rebuild:
        catalog.load()
        catalog.rebuild_from_files()
        print(f"\nCatalog rebuilt: {len(catalog.tracks)} tracks")
        for metric, stats in sorted(catalog.stats.items()):
            print(
                f"  {metric}: mean={stats['mean']:.4f} std={stats['std']:.4f} "
                f"range=[{stats['min']:.4f}, {stats['max']:.4f}] n={stats['count']}"
            )
    elif args.track:
        catalog.load()
        print(catalog.summary_card(args.track))
    else:
        catalog.load()
        if catalog.tracks:
            print(f"\nCatalog: {len(catalog.tracks)} tracks\n")
            for name in catalog.tracks:
                print(f"  {name}")
        else:
            print("Catalog is empty")


def _package_status(import_name, dist_name=None):
    """Return a short installed/missing status for an optional Python package."""
    import importlib.metadata
    import importlib.util

    if importlib.util.find_spec(import_name) is None:
        return "missing"
    try:
        version = importlib.metadata.version(dist_name or import_name)
        return f"installed ({version})"
    except importlib.metadata.PackageNotFoundError:
        return "installed (version unknown)"


def _run_probe(cmd, timeout=10):
    """Run a small diagnostic command and return a single-line status."""
    import subprocess

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return "missing"
    except subprocess.TimeoutExpired:
        return "timed out"

    text = (result.stdout or result.stderr or "").strip()
    first_line = text.splitlines()[0] if text else f"exit {result.returncode}"
    if result.returncode != 0:
        return f"failed: {first_line}"
    return first_line


def _tool_status(name, args=("--version",), timeout=10):
    """Return a diagnostic status for an executable on PATH."""
    import shutil

    path = shutil.which(name)
    if not path:
        return "missing"
    return f"{_run_probe([path, *args], timeout=timeout)} ({path})"


def _yt_dlp_version_line():
    """Return yt-dlp version using the same command path as downloads."""
    from .fetch import _yt_dlp_base_cmd

    return _run_probe(_yt_dlp_base_cmd() + ["--version"], timeout=10)


def _print_yt_dlp_component_versions():
    """Print yt-dlp and helper component versions after diagnostics/updates."""
    print(f"yt-dlp → {_yt_dlp_version_line()}")
    print(f"yt-dlp-ejs → {_package_status('yt_dlp_ejs', 'yt-dlp-ejs')}")
    print(f"curl_cffi → {_package_status('curl_cffi')}")


def cmd_doctor():
    """Print local runtime diagnostics for fetch/download reliability."""
    import importlib.metadata
    import platform
    import sys

    from .fetch import _yt_dlp_base_cmd

    try:
        galdr_version = importlib.metadata.version("galdr")
    except importlib.metadata.PackageNotFoundError:
        galdr_version = "dev"

    print("galdr doctor")
    print("=" * 60)
    print(f"galdr: {galdr_version}")
    print(f"Python: {platform.python_version()} ({sys.executable})")
    print()

    print("yt-dlp")
    print("-" * 60)
    print(f"command: {' '.join(_yt_dlp_base_cmd())}")
    _print_yt_dlp_component_versions()
    print()

    print("System media tools")
    print("-" * 60)
    print(f"ffmpeg: {_tool_status('ffmpeg', ('-version',))}")
    print(f"ffprobe: {_tool_status('ffprobe', ('-version',))}")
    print()

    print("JavaScript runtimes")
    print("-" * 60)
    print(f"deno: {_tool_status('deno')}")
    print(f"node: {_tool_status('node')}")
    print(f"phantomjs: {_tool_status('phantomjs')}")
    print()

    print("Impersonation targets")
    print("-" * 60)
    target_cmd = _yt_dlp_base_cmd() + ["--list-impersonate-targets"]
    import subprocess

    try:
        result = subprocess.run(target_cmd, capture_output=True, text=True, timeout=15)
    except subprocess.TimeoutExpired:
        print("timed out")
        return

    if result.returncode != 0:
        text = (result.stderr or result.stdout or "").strip()
        print(f"failed: {text.splitlines()[0] if text else 'unknown error'}")
        return

    lines = [
        line
        for line in result.stdout.splitlines()
        if line.strip()
        and not line.startswith("[info]")
        and not line.startswith("Client")
        and not line.startswith("-")
    ]
    if not lines:
        print("none available")
        return
    print(f"available: {len(lines)}")
    for line in lines[:8]:
        print(f"  {line}")
    if len(lines) > 8:
        print(f"  ... {len(lines) - 8} more")
    print()


def cmd_update_deps():
    """Update yt-dlp in the current Python environment."""
    import shutil
    import subprocess
    import sys

    print(f"Updating {YT_DLP_UPGRADE_SPEC} in current environment...")
    pip_check = subprocess.run(
        [sys.executable, "-m", "pip", "--version"],
        capture_output=True,
        text=True,
    )
    if pip_check.returncode == 0:
        cmd = [sys.executable, "-m", "pip", "install", "--upgrade", YT_DLP_UPGRADE_SPEC]
    elif shutil.which("uv"):
        print("pip is not available in this environment; using uv pip instead.")
        cmd = ["uv", "pip", "install", "--python", sys.executable, "--upgrade", YT_DLP_UPGRADE_SPEC]
    else:
        print(
            "yt-dlp update failed — pip is unavailable. Run: "
            f'python -m pip install --upgrade "{YT_DLP_UPGRADE_SPEC}"',
            file=sys.stderr,
        )
        sys.exit(1)

    result = subprocess.run(cmd, capture_output=False)
    if result.returncode == 0:
        _print_yt_dlp_component_versions()
    else:
        print(
            f'yt-dlp update failed — run: python -m pip install --upgrade "{YT_DLP_UPGRADE_SPEC}"',
            file=sys.stderr,
        )
        sys.exit(1)


def main():
    _ensure_cache_dirs()

    import importlib.metadata

    try:
        _version = importlib.metadata.version("galdr")
    except importlib.metadata.PackageNotFoundError:
        _version = "dev"

    parser = argparse.ArgumentParser(
        prog="galdr",
        description="Deterministic ears for AI agents. Audio in, listener-state traces out.",
    )
    parser.add_argument("--version", "-V", action="version", version=f"%(prog)s {_version}")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # listen
    listen_parser = subparsers.add_parser(
        "listen",
        aliases=["analyze"],
        help="Analyze an audio file",
    )
    listen_parser.add_argument(
        "audio",
        help="Path to audio file (WAV/MP3/FLAC/OGG/M4A/AIFF; ffmpeg-supported)",
    )
    listen_parser.add_argument("--name", help="Track name (default: from filename)")
    listen_parser.add_argument(
        "--analysis-dir",
        default=_path_default("GALDR_ANALYSIS_DIR", "analysis"),
        help="Output directory root (default: $GALDR_ANALYSIS_DIR or analysis)",
    )
    listen_parser.add_argument("--skip", help="Comma-separated modules to skip")
    listen_parser.add_argument("--only", help="Comma-separated modules to run (overrides skip)")
    listen_parser.add_argument("--no-catalog", action="store_true", help="Skip catalog indexing")
    listen_parser.add_argument(
        "--catalog-dir",
        default=None,
        help="Catalog state directory (default: $GALDR_CATALOG_DIR or ~/.galdr/)",
    )
    listen_parser.add_argument(
        "--hop-sec",
        type=float,
        default=0.5,
        help="Perception stream sample interval in seconds (default: 0.5)",
    )

    # cache
    cache_parser = subparsers.add_parser("cache", help="Inspect or repair analysis cache state")
    cache_parser.add_argument("slug", help="Track slug to inspect")
    cache_parser.add_argument(
        "--analysis-dir",
        default=_path_default("GALDR_ANALYSIS_DIR", "analysis"),
        help="Analysis directory root",
    )
    cache_parser.add_argument(
        "--reprocess",
        action="store_true",
        help="Reprocess stale artifacts when local audio exists",
    )
    cache_parser.add_argument(
        "--no-download",
        action="store_true",
        help="Do not suggest source redownload for stale artifacts",
    )
    cache_parser.add_argument(
        "--hop-sec",
        type=float,
        default=None,
        help="Perception stream sample interval when reprocessing",
    )

    # fetch
    fetch_parser = subparsers.add_parser("fetch", help="Download audio + context for a track")
    fetch_parser.add_argument(
        "url", nargs="?", help="YouTube URL (omit if audio already downloaded)"
    )
    fetch_parser.add_argument(
        "--name", default=None, help="Track slug (auto-derived from YouTube title if omitted)"
    )
    fetch_parser.add_argument(
        "--artist", default=None, help="Artist name for Wikipedia lookup (auto-derived if omitted)"
    )
    fetch_parser.add_argument(
        "--title", default=None, help="Song title for Wikipedia lookup (auto-derived if omitted)"
    )
    fetch_parser.add_argument(
        "--audio-dir",
        default=_path_default("GALDR_AUDIO_DIR", "audio"),
        help="Directory for audio files (default: $GALDR_AUDIO_DIR or audio)",
    )
    fetch_parser.add_argument(
        "--analysis-dir",
        default=_path_default("GALDR_ANALYSIS_DIR", "analysis"),
        help="Analysis directory root (default: $GALDR_ANALYSIS_DIR or analysis)",
    )
    fetch_parser.add_argument(
        "--analyze", action="store_true", help="Run galdr listen after download"
    )
    fetch_parser.add_argument(
        "--hop-sec",
        type=float,
        default=0.5,
        help="Perception stream sample interval when using --analyze (default: 0.5)",
    )
    fetch_parser.add_argument(
        "--no-download", action="store_true", help="Skip audio download (context only)"
    )
    fetch_parser.add_argument(
        "--cookies-from-browser",
        metavar="BROWSER[:PROFILE]",
        help=(
            "Load YouTube cookies from an installed browser profile via yt-dlp "
            "(explicit opt-in; for example: chrome or firefox:default-release)"
        ),
    )
    fetch_parser.add_argument("--no-wikipedia", action="store_true", help="Skip Wikipedia fetch")
    fetch_parser.add_argument("--no-lyrics", action="store_true", help="Skip lyrics/captions")
    fetch_parser.add_argument(
        "--wiki-artist", help="Exact Wikipedia article title for artist (overrides auto-lookup)"
    )
    fetch_parser.add_argument(
        "--wiki-song", help="Exact Wikipedia article title for song (overrides auto-lookup)"
    )
    fetch_parser.add_argument(
        "--censor",
        action="store_true",
        help="Sanitize explicit lyrics before saving (avoids content filter errors)",
    )

    # assemble
    assemble_parser = subparsers.add_parser(
        "assemble",
        help="Build a model prompt from context + analysis data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="""
Build a model prompt for a track. Output goes to stdout (pipe to a model or file).

Modes control what context is included:
  full     Everything available — best default, graceful degradation (DEFAULT)
  lyrics   galdr metrics + lyrics. Words, no story.
  context  galdr metrics + background. Story, no words.
  blind    galdr metrics only. Purest structural experience.

Templates prepend instruction rules to the data block:
  none     Data block only — add your own instructions (DEFAULT)
  arc      Listening experience template (body, attention, time — first sound to last)
  first    Alias for arc
  arc-family ARC lens router; some lenses share a read-along base and others are standalone
  inner-ear Provider-neutral discovery prompt for an audio-capable model

Prompt-family lenses:
  default       Public lyric/pop/general listening page
  sound         Sound-as-shape page: pressure, density, space, body, motion
  sound-sync    Sparse timed sound commentary; use text-free vocal timing for alignment
  dance         Movement contract: groove, build/drop, repetition, bodily use
  structure     Compact audit/debug witness
  meaning       Human situation carried by sound
  lyrics-study  Private lyric/music study before public quote reduction
  classical     Instrumental/classical/large-form listening page
  ritual        Private ritual reading: threshold, repeated gesture, listener role

Examples:
  galdr assemble 7-helvegen                              # full data, no instructions
  galdr assemble 7-helvegen --template arc               # full listening experience
  galdr assemble 7-helvegen --template arc-family --lens default
  galdr assemble 7-helvegen --mode blind --template arc  # structure only, no context
  galdr assemble 7-helvegen --mode blind > blind.md && galdr assemble 7-helvegen > full.md
  galdr assemble 7-helvegen --template inner-ear > inner-ear-prompt.md
  galdr assemble 7-helvegen --template arc --witness-packet inner-ear.json
  galdr assemble 7-helvegen --template arc --witness-packet hearing-stream.json
  galdr assemble 7-helvegen --lens sound-sync --mode blind --vocal-timing-packet vocal-timing.json
""",
    )
    assemble_parser.add_argument("slug", help="Track slug (e.g. 7-helvegen)")
    assemble_parser.add_argument(
        "--analysis-dir",
        default=_path_default("GALDR_ANALYSIS_DIR", "analysis"),
        help="Analysis directory (default: $GALDR_ANALYSIS_DIR or analysis)",
    )
    assemble_parser.add_argument(
        "--mode",
        default="full",
        choices=["full", "lyrics", "context", "blind"],
        help="What context to include (default: full)",
    )
    assemble_parser.add_argument(
        "--template",
        default="none",
        help="Instructions to prepend: none, arc, first, arc-family, arc-* lens alias, or a file path (default: none)",
    )
    assemble_parser.add_argument(
        "--lens",
        choices=[
            "default",
            "sound",
            "sound-sync",
            "dance",
            "structure",
            "meaning",
            "lyrics-study",
            "classical",
            "ritual",
        ],
        help="ARC reading contract to select; implies arc-family routing when --template is omitted",
    )
    assemble_parser.add_argument("--output", "-o", help="Write prompt to file instead of stdout")
    assemble_parser.add_argument(
        "--witness-packet",
        help="Include optional model witness JSON (inner-ear packet or hearing stream) as bounded evidence",
    )
    assemble_parser.add_argument(
        "--vocal-timing-packet",
        help="Include text-free vocal activity windows as bounded alignment evidence",
    )
    assemble_parser.add_argument(
        "--provenance-output",
        help="Write Galdr version and optional witness model provenance as JSON",
    )

    # inner-ear
    inner_ear_parser = subparsers.add_parser(
        "inner-ear",
        help="Generate an optional audio-model witness packet",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="""
Generate a bounded Inner Ear evidence packet by sending only the source audio
and listening contract to an audio-capable model. This command is optional,
uploads audio, and may incur provider charges. Normal Galdr analysis remains
local and requires no model API.

Gemini direct requires the optional dependency and GEMINI_API_KEY. OpenRouter
works with the base Galdr install, uses inline audio, and requires
OPENROUTER_API_KEY:
  pip install "galdr[gemini]"
  export GEMINI_API_KEY=...
  export OPENROUTER_API_KEY=...

Example:
  galdr inner-ear 7-helvegen --audio audio/7-helvegen.mp3 -o inner-ear.json
""",
    )
    inner_ear_parser.add_argument("slug", help="Track slug recorded in packet provenance")
    inner_ear_parser.add_argument("--audio", required=True, help="Exact source audio file")
    inner_ear_parser.add_argument(
        "--provider",
        choices=("gemini", "openrouter"),
        default="gemini",
        help="Audio-model transport (default: gemini)",
    )
    inner_ear_parser.add_argument(
        "--model",
        default=None,
        help="Model ID (provider default when omitted)",
    )
    inner_ear_parser.add_argument(
        "--output", "-o", default="inner-ear.json", help="Packet output path"
    )
    inner_ear_parser.add_argument(
        "--force", action="store_true", help="Replace an existing output packet"
    )

    # packet
    packet_parser = subparsers.add_parser(
        "packet",
        help="Export a generic evidence packet for a track",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="""
Export a generic evidence packet for a track.  Packets collect artifacts,
observations, timeline events, sources, claims, and collections without deciding
how a downstream consumer should write about the music.

Examples:
  galdr packet 7-helvegen
  galdr packet 7-helvegen --output packet.json
""",
    )
    packet_parser.add_argument("slug", help="Track slug (e.g. 7-helvegen)")
    packet_parser.add_argument(
        "--analysis-dir",
        default=_path_default("GALDR_ANALYSIS_DIR", "analysis"),
        help="Analysis directory (default: $GALDR_ANALYSIS_DIR or analysis)",
    )
    packet_parser.add_argument("--output", "-o", help="Write packet JSON to file instead of stdout")

    # frames
    frames_parser = subparsers.add_parser(
        "frames",
        help="Extract and describe video frames (target count, event-anchored + coverage)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="""
Select a TARGET number of frames from two sources:
  - Event anchors: structural moments (silences, pattern breaks) scored by importance
  - Coverage fill: gap-bisection sampling of underrepresented timeline regions

A track with 2 structural events gets the same number of frames as one with 20.
Requires OPENAI_API_KEY for vision descriptions.

Examples:
  galdr frames 7-helvegen --url https://youtube.com/watch?v=...   # download + describe
  galdr frames 7-helvegen                                          # if video/ exists
  galdr frames 7-helvegen --dry-run                               # show frame plan only
  galdr frames 7-helvegen --target 8                              # fewer frames
  galdr frames 7-helvegen --target 20                             # denser coverage
  galdr frames 7-helvegen --anchor-ratio 0.4                      # more coverage frames
""",
    )
    frames_parser.add_argument("slug", help="Track slug (e.g. 7-helvegen)")
    frames_parser.add_argument("--url", help="YouTube URL to download video from")
    frames_parser.add_argument("--video", help="Explicit path to video file")
    frames_parser.add_argument(
        "--video-dir", default=None, help="Directory to search/save video files (default: video/)"
    )
    frames_parser.add_argument(
        "--analysis-dir",
        default=_path_default("GALDR_ANALYSIS_DIR", "analysis"),
        help="Analysis directory root (default: $GALDR_ANALYSIS_DIR or analysis)",
    )
    frames_parser.add_argument(
        "--target", type=int, default=12, help="Total number of frames to select (default: 12)"
    )
    frames_parser.add_argument(
        "--anchor-ratio",
        type=float,
        default=0.6,
        help="Fraction of frames from structural events (default: 0.6)",
    )
    frames_parser.add_argument(
        "--dry-run", action="store_true", help="Show frame plan without extracting frames"
    )

    # update-deps
    subparsers.add_parser(
        "update-deps",
        help="Update yt-dlp in the current Python environment",
    )

    # doctor
    subparsers.add_parser(
        "doctor",
        help="Show local dependency diagnostics for YouTube/audio downloads",
    )

    # catalog
    catalog_parser = subparsers.add_parser(
        "catalog", help="Local analysis index (operator tooling)"
    )
    catalog_parser.add_argument(
        "--catalog-dir", default=None, help="Catalog state directory (default: ~/.galdr/)"
    )
    catalog_parser.add_argument(
        "--analysis-dir",
        default=_path_default("GALDR_ANALYSIS_DIR", "analysis"),
        help="Analysis directory",
    )
    catalog_parser.add_argument(
        "--rebuild", action="store_true", help="Rebuild from analysis files"
    )
    catalog_parser.add_argument("--track", help="Show summary card for a specific track")

    args = parser.parse_args()

    if args.command in {"listen", "analyze"}:
        cmd_listen(args)
    elif args.command == "fetch":
        cmd_fetch(args)
    elif args.command == "cache":
        cmd_cache(args)
    elif args.command == "assemble":
        cmd_assemble(args)
    elif args.command == "inner-ear":
        cmd_inner_ear(args)
    elif args.command == "packet":
        cmd_packet(args)
    elif args.command == "frames":
        cmd_frames(args)
    elif args.command == "catalog":
        cmd_catalog(args)
    elif args.command == "update-deps":
        cmd_update_deps()
    elif args.command == "doctor":
        cmd_doctor()
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
