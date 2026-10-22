#!/usr/bin/env python3
"""Boundary-candidate helpers for album/interlude segmentation.

Arc spans describe listener-state regimes.  Boundary candidates describe
possible song or section cuts: silence/interlude zones plus evidence that
the state resets after the gap.
"""

from __future__ import annotations


def _num(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _mean(rows: list[dict], key: str, default: float = 0.0) -> float:
    if not rows:
        return default
    return sum(_num(row.get(key), default) for row in rows) / len(rows)


def _max_delta(before: dict[str, float], after: dict[str, float]) -> float:
    keys = ("attention", "pattern", "pressure", "body", "weight", "surface_density")
    return min(1.0, max(abs(after.get(key, 0.0) - before.get(key, 0.0)) for key in keys))


def _state_delta(before: dict[str, float], after: dict[str, float]) -> float:
    """Strongest normalized listener-state change, excluding raw loudness scale."""
    keys = ("attention", "pattern", "pressure", "body", "weight", "surface_density")
    return min(1.0, max(abs(after.get(key, 0.0) - before.get(key, 0.0)) for key in keys))


def _acoustic_delta(before: dict[str, float], after: dict[str, float]) -> float:
    """Normalized supporting change from energy/loudness surface."""
    rms_delta = abs(after.get("rms_energy", 0.0) - before.get("rms_energy", 0.0)) * 2.0
    density_delta = abs(after.get("surface_density", 0.0) - before.get("surface_density", 0.0))
    loudness_delta = abs(after.get("loudness_lufs", 0.0) - before.get("loudness_lufs", 0.0)) / 20.0
    return min(1.0, max(rms_delta, density_delta, loudness_delta))


def _is_gap_frame(frame: dict) -> bool:
    """Return true for frames that can plausibly separate songs/sections."""
    if not bool(frame.get("silence")):
        return False
    rms = _num(frame.get("rms_energy"), 1.0)
    density = _num(frame.get("surface_density"), 1.0)
    depth = _num(frame.get("silence_depth_db"), 0.0)
    lufs = frame.get("loudness_lufs")
    loudness_floor = lufs is not None and _num(lufs, 0.0) <= -55.0
    return rms < 0.01 or density < 0.12 or depth <= -35.0 or loudness_floor


def _row_t(row: dict, index: int, hop_sec: float) -> float:
    return _num(row.get("t", row.get("time")), index * hop_sec)


def _unwrap_stream_payload(stream: list[dict] | dict) -> tuple[list[dict], float | None]:
    """Accept either raw stream rows or the wrapped ``*_stream.json`` payload."""
    if isinstance(stream, dict):
        wrapped = stream.get("stream")
        if isinstance(wrapped, list):
            hop = stream.get("stream_hop_sec")
            try:
                return wrapped, float(hop) if hop is not None else None
            except (TypeError, ValueError):
                return wrapped, None
        return [], None
    return stream, None


def _summarize_window(rows: list[dict]) -> dict[str, float]:
    return {
        "attention": _mean(rows, "attention"),
        "pattern": _mean(rows, "pattern"),
        "pressure": _mean(rows, "pressure"),
        "body": _mean(rows, "body"),
        "weight": _mean(rows, "weight"),
        "surface_density": _mean(rows, "surface_density"),
        "rms_energy": _mean(rows, "rms_energy"),
        "loudness_lufs": _mean(
            [row for row in rows if row.get("loudness_lufs") is not None], "loudness_lufs"
        ),
    }


def derive_boundary_candidates(
    stream: list[dict] | dict,
    *,
    hop_sec: float | None = None,
    min_gap_sec: float = 3.0,
    context_sec: float = 4.0,
    merge_gap_sec: float = 2.0,
    include_reset_points: bool = False,
    reset_window_sec: float = 4.0,
) -> list[dict]:
    """Find possible song/interlude boundaries from silence plus reset evidence.

    These are deliberately not arc transitions.  A candidate marks a low-energy
    gap and estimates whether the material after it feels like continuation,
    reset, withdrawal, or terminal decay.
    """
    stream, payload_hop_sec = _unwrap_stream_payload(stream)
    if hop_sec is None:
        hop_sec = payload_hop_sec

    if not stream:
        return []

    if hop_sec is None:
        if len(stream) >= 2:
            hop_sec = max(0.001, _row_t(stream[1], 1, 1.0) - _row_t(stream[0], 0, 1.0))
        else:
            hop_sec = 1.0

    rows = [dict(row, _boundary_t=_row_t(row, i, hop_sec)) for i, row in enumerate(stream)]
    runs: list[list[dict]] = []
    current: list[dict] = []
    for row in rows:
        if _is_gap_frame(row):
            current.append(row)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)

    merged_runs: list[list[dict]] = []
    for run in runs:
        if not merged_runs:
            merged_runs.append(run)
            continue
        previous_end = merged_runs[-1][-1]["_boundary_t"] + hop_sec
        if run[0]["_boundary_t"] - previous_end <= merge_gap_sec:
            merged_runs[-1].extend(run)
        else:
            merged_runs.append(run)

    duration = rows[-1]["_boundary_t"] + hop_sec
    candidates: list[dict] = []
    for run in merged_runs:
        start = run[0]["_boundary_t"]
        end = run[-1]["_boundary_t"] + hop_sec
        gap_sec = end - start
        if gap_sec < min_gap_sec:
            continue

        pre_rows = [row for row in rows if start - context_sec <= row["_boundary_t"] < start]
        post_rows = [row for row in rows if end <= row["_boundary_t"] < end + context_sec]
        before = _summarize_window(pre_rows)
        after = _summarize_window(post_rows)
        reset_strength = _max_delta(before, after) if pre_rows and post_rows else 0.0

        if start <= 2.0:
            kind = "opening_gap"
        elif end >= max(duration - 3.0, 0.0):
            kind = "ending_gap"
        elif reset_strength >= 0.28:
            kind = "probable_boundary"
        elif gap_sec >= 8.0:
            kind = "possible_boundary"
        else:
            kind = "interlude_gap"

        reentry_strength = 0.0
        if pre_rows and post_rows:
            reentry_strength = max(0.0, after["attention"] - before["attention"])
            reentry_strength += max(0.0, after["pressure"] - before["pressure"]) * 0.5
            reentry_strength = min(1.0, reentry_strength)

        confidence = 0.30
        confidence += min(gap_sec / 20.0, 0.35)
        confidence += min(reset_strength, 0.30)
        if kind in {"opening_gap", "ending_gap"}:
            confidence = max(confidence, 0.70)
        elif kind == "probable_boundary":
            confidence += 0.10
        elif kind == "interlude_gap":
            confidence -= 0.12
        confidence = max(0.0, min(0.95, confidence))

        candidates.append(
            {
                "start": round(start, 2),
                "end": round(end, 2),
                "duration": round(gap_sec, 2),
                "kind": kind,
                "confidence": round(confidence, 3),
                "reset_strength": round(reset_strength, 3),
                "reentry_strength": round(reentry_strength, 3),
                "mean_rms_energy": round(_mean(run, "rms_energy"), 5),
                "mean_surface_density": round(_mean(run, "surface_density"), 3),
                "min_loudness_lufs": round(
                    min(_num(row.get("loudness_lufs"), 0.0) for row in run), 1
                ),
            }
        )
    if include_reset_points:
        window_frames = max(4, int(round(reset_window_sec / hop_sec)))
        stride = max(1, window_frames // 3)
        blocked_ranges = [
            (candidate["start"] - merge_gap_sec, candidate["end"] + merge_gap_sec)
            for candidate in candidates
        ]
        existing_times = [candidate["start"] for candidate in candidates] + [
            candidate["end"] for candidate in candidates
        ]

        for midpoint in range(window_frames, len(rows) - window_frames, stride):
            t = rows[midpoint]["_boundary_t"]
            if any(start <= t <= end for start, end in blocked_ranges):
                continue
            if any(abs(t - existing) <= reset_window_sec for existing in existing_times):
                continue

            before_rows = rows[midpoint - window_frames : midpoint]
            after_rows = rows[midpoint : midpoint + window_frames]
            if any(_is_gap_frame(row) for row in before_rows + after_rows):
                continue

            before = _summarize_window(before_rows)
            after = _summarize_window(after_rows)
            state_reset = _state_delta(before, after)
            acoustic_reset = _acoustic_delta(before, after)
            pressure_turn = after["pressure"] - before["pressure"]
            weight_release = before["weight"] - after["weight"]
            strongest_turn = max(abs(pressure_turn), abs(weight_release), acoustic_reset)

            if state_reset < 0.11 or acoustic_reset < 0.09 or strongest_turn < 0.11:
                continue

            confidence = 0.28 + min(state_reset, 0.24) + min(acoustic_reset, 0.22)
            confidence += min(max(0.0, strongest_turn - 0.12), 0.12)
            confidence = max(0.0, min(0.78, confidence))
            candidates.append(
                {
                    "start": round(t, 2),
                    "end": round(t, 2),
                    "duration": 0.0,
                    "kind": "reset_point",
                    "confidence": round(confidence, 3),
                    "reset_strength": round(state_reset, 3),
                    "reentry_strength": round(
                        max(0.0, after["attention"] - before["attention"]), 3
                    ),
                    "state_reset": round(state_reset, 3),
                    "acoustic_reset": round(acoustic_reset, 3),
                    "pressure_turn": round(pressure_turn, 3),
                    "weight_release": round(weight_release, 3),
                    "mean_rms_energy": round((before["rms_energy"] + after["rms_energy"]) / 2.0, 5),
                    "mean_surface_density": round(
                        (before["surface_density"] + after["surface_density"]) / 2.0, 3
                    ),
                    "min_loudness_lufs": round(
                        min(before["loudness_lufs"], after["loudness_lufs"]), 1
                    ),
                }
            )
            existing_times.append(t)

    return sorted(candidates, key=lambda candidate: (candidate["start"], candidate["end"]))


def _reset_rank_score(candidate: dict) -> float:
    """Rank a reset point as a possible structural turn, not a gap boundary."""
    confidence = _num(candidate.get("confidence"), 0.0)
    state_reset = _num(candidate.get("state_reset", candidate.get("reset_strength")), 0.0)
    acoustic_reset = _num(candidate.get("acoustic_reset"), 0.0)
    pressure_turn = abs(_num(candidate.get("pressure_turn"), 0.0))
    weight_release = max(0.0, _num(candidate.get("weight_release"), 0.0))
    return (
        confidence * 0.35
        + state_reset * 0.25
        + acoustic_reset * 0.20
        + pressure_turn * 0.12
        + weight_release * 0.08
    )


def rank_reset_candidates(
    candidates: list[dict],
    *,
    top_n: int = 8,
    min_spacing_sec: float = 18.0,
    min_rank_score: float = 0.0,
) -> list[dict]:
    """Return a small ranked set of reset-point candidates.

    Reset points are structural-turn evidence, not acoustic boundary evidence.
    This helper deliberately keeps them separate from silence/gap candidates so
    callers cannot accidentally inflate them into confident section cuts.
    """
    reset_points = [candidate for candidate in candidates if candidate.get("kind") == "reset_point"]
    ranked: list[dict] = []
    for candidate in reset_points:
        score = _reset_rank_score(candidate)
        if score < min_rank_score:
            continue
        ranked.append({**candidate, "rank_score": round(score, 3)})

    ranked.sort(key=lambda candidate: (-candidate["rank_score"], _num(candidate.get("start"))))

    selected: list[dict] = []
    for candidate in ranked:
        start = _num(candidate.get("start"))
        if any(abs(start - _num(existing.get("start"))) < min_spacing_sec for existing in selected):
            continue
        selected.append(candidate)
        if len(selected) >= top_n:
            break

    return sorted(selected, key=lambda candidate: _num(candidate.get("start")))


def align_candidates_to_sections(
    candidates: list[dict],
    sections: list[dict],
    *,
    tolerance_sec: float = 12.0,
) -> dict:
    """Compare acoustic boundary candidates with known section starts.

    Sections may come from operator-supplied timestamps or reviewed annotations.
    Candidate starts and ends are both considered because a chapter marker can
    sit anywhere inside the low-energy gap that separates two sections.
    """
    matches: list[dict] = []
    missed_sections: list[dict] = []
    used_candidates: set[int] = set()

    for section in sections:
        section_start = _num(section.get("start", section.get("start_time")), 0.0)
        best: tuple[float, int, dict] | None = None
        for idx, candidate in enumerate(candidates):
            start_delta = abs(_num(candidate.get("start")) - section_start)
            end_delta = abs(_num(candidate.get("end")) - section_start)
            delta = min(start_delta, end_delta)
            if best is None or delta < best[0]:
                best = (delta, idx, candidate)
        if best is None or best[0] > tolerance_sec:
            missed_sections.append(
                {
                    "section": section.get("title") or section.get("name") or "untitled",
                    "start": round(section_start, 2),
                }
            )
            continue

        delta, idx, candidate = best
        used_candidates.add(idx)
        matches.append(
            {
                "section": section.get("title") or section.get("name") or "untitled",
                "section_start": round(section_start, 2),
                "candidate_start": candidate.get("start"),
                "candidate_end": candidate.get("end"),
                "candidate_kind": candidate.get("kind"),
                "delta": round(delta, 2),
                "confidence": candidate.get("confidence"),
                "reset_strength": candidate.get("reset_strength"),
            }
        )

    extra_candidates = [
        candidate for idx, candidate in enumerate(candidates) if idx not in used_candidates
    ]
    deltas = [match["delta"] for match in matches]
    return {
        "section_count": len(sections),
        "candidate_count": len(candidates),
        "match_count": len(matches),
        "missed_count": len(missed_sections),
        "extra_count": len(extra_candidates),
        "mean_abs_delta": round(sum(deltas) / len(deltas), 2) if deltas else None,
        "max_abs_delta": round(max(deltas), 2) if deltas else None,
        "matches": matches,
        "missed_sections": missed_sections,
        "extra_candidates": extra_candidates,
    }


def build_section_boundary_report(
    candidates: list[dict],
    sections: list[dict],
    *,
    tolerance_sec: float = 12.0,
    near_miss_sec: float = 30.0,
) -> dict:
    """Format chapter/acoustic-boundary agreement without merging evidence types.

    ``align_candidates_to_sections`` gives a compact scorecard.  This helper is
    intentionally a private reporting contract for experiments: declared
    sections stay declared sections, acoustic boundary candidates stay acoustic
    evidence, and near misses remain weaker than matches.
    """
    alignment = align_candidates_to_sections(candidates, sections, tolerance_sec=tolerance_sec)
    matched_starts = {match["section_start"] for match in alignment["matches"]}
    matched_candidate_keys = {
        (match["candidate_start"], match["candidate_end"]) for match in alignment["matches"]
    }

    near_misses: list[dict] = []
    sections_without_acoustic_boundary: list[dict] = []
    for section in sections:
        section_name = section.get("title") or section.get("name") or "untitled"
        section_start = round(_num(section.get("start", section.get("start_time")), 0.0), 2)
        if section_start in matched_starts:
            continue

        best: tuple[float, dict] | None = None
        for candidate in candidates:
            start_delta = abs(_num(candidate.get("start")) - section_start)
            end_delta = abs(_num(candidate.get("end")) - section_start)
            delta = min(start_delta, end_delta)
            if best is None or delta < best[0]:
                best = (delta, candidate)

        if best is not None and best[0] <= near_miss_sec:
            delta, candidate = best
            near_misses.append(
                {
                    "section": section_name,
                    "section_start": section_start,
                    "nearest_candidate_start": candidate.get("start"),
                    "nearest_candidate_end": candidate.get("end"),
                    "nearest_candidate_kind": candidate.get("kind"),
                    "delta": round(delta, 2),
                    "confidence": candidate.get("confidence"),
                }
            )
            continue

        sections_without_acoustic_boundary.append({"section": section_name, "start": section_start})

    acoustic_boundaries_without_declared_section = [
        candidate
        for candidate in candidates
        if (candidate.get("start"), candidate.get("end")) not in matched_candidate_keys
    ]

    return {
        "summary": {
            "declared_section_count": len(sections),
            "acoustic_candidate_count": len(candidates),
            "matched_count": len(alignment["matches"]),
            "near_miss_count": len(near_misses),
            "section_without_acoustic_boundary_count": len(sections_without_acoustic_boundary),
            "acoustic_without_declared_section_count": len(
                acoustic_boundaries_without_declared_section
            ),
            "tolerance_sec": tolerance_sec,
            "near_miss_sec": near_miss_sec,
        },
        "matched_declared_sections": alignment["matches"],
        "near_misses": near_misses,
        "sections_without_acoustic_boundary": sections_without_acoustic_boundary,
        "acoustic_boundaries_without_declared_section": acoustic_boundaries_without_declared_section,
    }
