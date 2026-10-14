# The Galdr Perception Model

Galdr derives time-indexed listener-state proxies from audio. They help inspect changes in rhythmic grip, pressure, and texture; they do not measure any particular listener’s engagement or feelings.

Galdr does not run an LLM during analysis. It is the deterministic listening front-end: it turns audio into listener-state traces that downstream AI agents, scripts, or humans can interpret.

---

## The Listener

The central model is a listener who starts outside the music, gets pulled in, holds attention, and eventually releases. Attention behaves like a resonant system: it takes time to reach full amplitude, sustains efficiently once coupled, and rings down slowly when excitation stops. The music either finds the listener's frequency, or it doesn't.

The resonance metaphor guides interpretation; each metric remains a signal-derived feature or heuristic, not a calibrated perceptual measurement.

Metric changes should be proved with a before/after listening test, not just a cleaner aggregate number. See [Listening-Test Workflow](listening-tests/README.md) for the release standard.

---

## Metric Vocabulary

Galdr keeps three layers separate:

| Field | Display name | Prose meaning |
|---|---|---|
| `attention` | Attention | beat-derived continuity that may support a felt hold |
| `pattern` | Pattern | the music keeps carried time intact |
| `pulse` | Pulse | the measured pulse is stable |
| `body` | Body | the pulse takes the body, not just the ear |
| `body_capture` | Body capture | the rhythm seizes motor attention, comfortable or not |
| `body_comfort` | Body comfort | the captured body can settle into the pulse |
| `groove_comfort` | Groove comfort | the pulse gives the body a usable seat |
| `accent_phase_drift` | Accent phase drift | local attacks lean around the beat grid |
| `metric_tension` | Metric tension | a stable pulse is pressured by competing grids |
| `expectation_debt` | Expectation debt | unresolved local tension is being carried forward |
| `release_force` | Release force | accumulated pressure is being paid back or opened |
| `section_gravity` | Section gravity | the moment feels like an anchor rather than passage material |
| `surface_density` | Surface density | local event-load/detail is high or sparse |
| `weight` | Weight | weight, drag, suspension, or room-pressure arrives |
| `weight_arc` | Weight arc | where the track puts macro weight over time |
| `pressure` | Pressure | pressure builds, releases, sustains, or empties |
| `surface_balance` | Surface balance | signed harmonic-side versus percussive-side energy |
| `harmonic_pull` | Harmonic pull | tonnetz movement relative to this track’s own peak |
| `chroma_motion` | Chroma motion | harmonic color changes over time |
| `tonal_anchor` | Tonal anchor | detected local root-class share, not key persistence |
| `pitch_grid` | Pitch grid | concentration across chroma pitch classes, not tuning accuracy |
| `interval_coherence` | Interval coherence | pitch classes organize into stable relations |
| `overtone_fit` | Overtone fit | detected harmonic-slot coverage and positional closeness |
| `overtone_density` | Overtone density | fraction of eligible harmonic slots matched, including the fundamental |
| `foreground_line` | Foreground line | pYIN pitch-extraction probability, not source identity |

Field names are schema. Display names are UI and documentation. Prose meaning is what an agent should write instead of reciting fields.

---

## Core Metrics

### `attention`
A local beat-derived continuity proxy. `0.0` means insufficient or irregular beat evidence in the window; values near `1.0` mean regular, sufficiently dense beat evidence. These are not measured resonance or listener lock.

Implementation evidence: rolling beat regularity and beat density over a 4-second window. Regular intervals with enough beat evidence produce high attention; missing, sparse, or irregular beat evidence lowers it.

Not a quality judgment or a measured listener response. The score may persist through a brief gap if enough beats remain in its window; recovery depends on subsequent beat evidence, not a verified listener re-entry.

---

### `pressure`
Direction of heard pressure change. Positive = building. Negative = releasing. Near zero = sustaining.

Implementation evidence: short-term EBU R128/LUFS loudness, smoothed over 8 seconds, then differenced and normalized by this track’s maximum absolute delta into a pressure-motion curve. This is a loudness-motion proxy for a possible pressure reading, not a calibrated pressure sensation or a direct measure of listener attention.

LUFS is implementation evidence, not listening language. In prose, translate it:

- rising loudness → pressure comes forward, gathers, fills the room
- falling loudness → pressure releases, loosens, drops away
- stable loudness → measured pressure holds or sustains; listen for any felt coupling
- loudness floor / detected low-level interval → the structure may seem to empty or depart; beat evidence and listener attention are separate

Do not write "LUFS rises from -27 to -20" in experience prose. That belongs in debugging or regression notes. A high beat-derived attention score with negative pressure can support an exhale-over-continuity reading, but does not prove resonance or listener lock. Negative pressure is not failure.

---

### `surface_balance`
Display name: **Surface balance**. Where the track's weight sits between sustained harmonic sound and percussive impact. Negative = sustained/harmonic-side dominant. Positive = percussive dominant; neither side identifies an instrument or voice.

Implementation evidence: harmonic/percussive source separation energy, smoothed at the perception-stream hop. Very low total energy is treated as neutral rather than forcing a false surface-balance claim.

The perception stream and ARC use signed `surface_balance` (-1 harmonic, 0 balanced, +1 percussive). The full-track report retains its historical `surface_balance` field as the unsigned percussive fraction P/(P+H) for old readers. New reports add `percussive_fraction` and `surface_balance_signed`, plus `surface_balance_semantics: percussive_fraction_legacy_v1`; catalog entries preserve the legacy value and expose the signed field separately. A legacy catalog fraction alone cannot establish a signed balance: zero can mean either harmonic-only audio or no energy. Catalog/CLI display the labeled fraction and mark signed balance unavailable unless explicit signed data or positive harmonic/percussive energy weights exist. Body and Weight still use the unsigned fraction internally. Local stream estimates and full-track weights need not have the same value.

Deep negative values show more sustained/harmonic-side energy; a listener might hear voice, drone, strings, choir, or tonal atmosphere there, but the balance does not identify the source. Strong positive values show more percussive-side energy; strike, groove, or drum-forward physicality is a listening interpretation.

---

### `body_capture`, `body_comfort`, and `groove_comfort`
`body_capture` and `body_comfort` split two things that used to collapse into one Body reading.

`body_capture` measures whether the rhythm has seized motor attention. It can be high in dance music, funk, metal, minimalism, ritual music, or anything where the pulse takes the body. It does not mean the listener is comfortable.

`body_comfort` measures whether the captured body can settle. A pocket groove can have high capture and high comfort. Punishing, stiff, pressurized, or hostile music can have high capture and low comfort. That distinction matters: two tracks may both seize the body, but they may not give the body the same kind of seat.

`groove_comfort` is the local stream form of that comfort reading. It blends motor entrainment and pattern, then reduces comfort when pressure and accent drift make the groove harder to inhabit.

In prose, use capture language for seizure and motor grip; use comfort language for pocket, ease, seat, bracing, or withheld comfort.

---

### `accent_phase_drift` and `metric_tension`
`accent_phase_drift` measures how much local attacks spread around the beat grid instead of landing in one stable phase. High drift can mean accents are leaning, walking around the barline, or creating local grid friction. It is not proof of a notated polyrhythm.

`metric_tension` is a track-level estimate of competing metric pressure. It looks for alternate tempo or periodicity evidence that does not collapse into simple half-time or double-time readings. Strong values mean the listener can feel the grid while another cycle leans against it.

Tempo evidence should be translated before it reaches listening prose. Do not write raw BPM values in an experience. Write the felt pulse instead: slow, fast, dragging, rushing, steady, doubled, halved, leaning forward, or pulling against the main grid. Raw BPM belongs in debugging, comparison packets, and regression notes.

This is deliberately conservative language. `metric_tension` is not a full polyrhythm detector. Treat it as cross-rhythm pressure evidence. If the dominant experience is motor capture or pressure hold, the prompt may keep metric tension as a technical underlayer rather than making it the headline.

---

### `expectation_debt` and `release_force`
`expectation_debt` is a listener-state accumulator. It rises when disruption, pressure, accent drift, or low groove comfort carry unresolved tension forward. It falls when release behavior pays some of that debt back.

`release_force` measures how consequential a local drop, exhale, or opening is, based on negative pressure and the immediately prior debt. A quieting moment with little prior debt may be audible but low-release; a drop after prolonged pressure can feel earned.

These are not claims about composer intent. They are evidence about whether the listener is being asked to keep carrying expectation, and whether a release has enough prior pressure behind it to matter.

---

### `section_gravity` and `surface_density`
`section_gravity` measures whether a moment feels like an anchor rather than passage material. It combines local pattern, attention, motor entrainment, and beat-grid stability. High section gravity is not automatically a chorus or formal section; it means the listener has a floor.

`surface_density` measures local detail-load independent of raw loudness. High density means busy, particulate, detailed, or texturally loaded. Low density means sparse, smooth, sustained, or wall-like. Density is not heaviness: a loud sustained wall can be low-density, and a quiet texture can be dense.

---

### `pattern`
How reliably the music keeps its pattern intact. `pattern = 1.0 - disruption`. High = steady pulse, stable texture, and few structural surprises. Low = irregular pulse, sudden break, or sharp textural reorientation.

`disruption` is a weighted blend of three expectation failures:

- **Beat disruption** (`40%`) — recent beat timing predicts the next beat, but the beat arrives late/early or does not arrive.
- **Spectral disruption** (`35%`) — spectral flux rises above its local average; the timbral surface changes faster than the surrounding context.
- **Energy disruption** (`25%`) — RMS energy jumps or drops faster than its local trend.

For `type: pattern_break`, the beat/spectral/energy scores appear in the event’s `description` string, not as separately addressable JSON fields. The `pattern_breaks` list also includes attention-shift and silence event types.

High pattern is not rigidity or proof of ritual intent. In music heard as ritual or ceremonial, sustained regularity may give a listener room to stop tracking the beat and go somewhere else. A high `mean_pattern` alone says only that these disruptions were scarce; whether the passage has depth is a listening judgment.

---

### `pitch_grid`
How concentrated chroma energy is among 12 pitch classes. Higher values mean fewer classes dominate; lower values mean energy is spread across more classes. This does not score intonation or temperament.

Implementation evidence: `1 - entropy(normalized_chroma) / log2(12)` after temporal smoothing; low-energy frames return zero. Chroma has already folded energy into pitch classes.

A low score can come from a well-tuned, pitch-class-dense passage. It does not identify bends, microtonality, folk-natural tuning, or poor tuning.

---

### `interval_coherence`
How concentrated the pitch content is around simple, stable harmonic relationships. High values feel fused, settled, and easy for the ear to organize. Low values feel more spread, harmonically complex, or ambiguous.

Implementation evidence: active chroma pitch-class pairs are scored against simple just-intonation interval relationships, weighted by chroma energy. This is harmony-side evidence: it looks at pitch-class organization, not the raw overtone spectrum.

---

### `harmonic_pull`
Relative movement in the track’s smoothed tonnetz trace. Higher values identify more motion relative to this track’s own peak; lower values identify less. They do not directly measure dissonance or unease.

Implementation evidence: smoothed tonnetz velocity divided by its maximum within this track when nonzero. A nonstatic trace peaks at 1.0 regardless of absolute movement, so means cannot establish an absolute cross-track motion or tension ordering.

Tension is not automatically negative. A track can use harmonic pull as propulsion, unease, color, or release preparation.

---

### `overtone_fit`
Detected harmonic-slot coverage multiplied by positional closeness around an estimated fundamental. This is not a purity, roughness, or absolute harmonic-correctness rating.

Implementation evidence: the matched harmonic count (including the fundamental) divided by eligible slots, multiplied by closeness within a cent tolerance. Peak magnitudes do not weight this fit. A pure fundamental alone can score low because coverage is sparse. This is overtone-side evidence: it looks at the spectrum around the detected fundamental, not the chord progression.

---

### Silences
Detected low-level intervals with start time, duration, and depth in dB relative to the file’s maximum RMS. A `-80dB` reading is a deep relative dip near the analysis floor, not proof of absolute silence; `-40dB` is a shallower relative dip, not a calibrated perceptual threshold.

Multiple detected gaps clustering at a track’s end, getting progressively longer and deeper, can suggest the music departing in stages. If the beat-derived attention score returns to `0.9+` after each gap, rhythmic continuity has returned in the analysis. A listener may hear departure and renewed grip together; neither response nor compositional intent is measured by those scores.

---

### `weight_arc`
Display name: **Weight arc**. The track divided into segments with mean and peak energy per segment — the macro shape of where the music puts its weight. Independent from beat-derived attention: low-energy sections may still feel resonant, but that response is not measured here.

---

## Metric Evidence Summary

| Metric | Primary evidence | Listener-state reading |
|---|---|---|
| `attention` | Beat regularity × beat density in rolling windows | Candidate rhythmic continuity, not observed listener attention |
| `pressure` / `pressure_state` | Short-term LUFS movement | Whether pressure builds, releases, sustains, or empties |
| `pattern` | `1.0 - disruption`; disruption = beat + spectral + energy expectation failures | How intact the musical pattern feels |
| `body_capture` | Local motor capture before comfort penalties | Whether rhythm seizes motor attention |
| `body_comfort` / `groove_comfort` | Body capture reduced by pressure and accent phase drift | Whether the captured body can settle into the pulse |
| `accent_phase_drift` | Circular phase dispersion of onsets against beat positions | Whether attacks sit on the grid or lean around it |
| `metric_tension` | Trusted pulse plus competing non-simple tempo/grid evidence | Whether the pulse is being pressured by another metric layer |
| `expectation_debt` | Accumulated disruption, pressure, drift, and low comfort | Whether unresolved expectation is being carried forward |
| `release_force` | Negative pressure weighted by prior debt | Whether a drop or opening pays back accumulated pressure |
| `section_gravity` | Attention, pattern, motor entrainment, and grid stability | Whether a moment feels like a local anchor |
| `surface_density` | Onset density plus spectral/energy surface motion | How busy or sparse the surface feels |
| `surface_balance` / Surface balance | Harmonic/percussive separated energy | Whether weight sits in sustained tone or attack |
| `pitch_grid` | Entropy-based concentration across 12 chroma pitch classes | How many classes dominate; not intonation accuracy |
| `interval_coherence` | Chroma interval relationships weighted by energy | How easily pitch classes organize into stable relations |
| `harmonic_pull` | Track-max-normalized tonnetz velocity | Relative harmonic motion within this analysis, not absolute dissonance |
| `chroma_motion` | Windowed mean adjacent smoothed-chroma cosine distance, absolute scale | How much pitch-class color changes per adjacent analysis frame |
| `tonal_anchor` | Detected KK-profile root’s share of local chroma | Root-class share in this window, not key-center persistence or felt home |
| `overtone_fit` | Matched harmonic-slot coverage × positional closeness | Detected fit around an estimated fundamental; not purity |
| `overtone_density` | Fraction of eligible harmonic slots matched | Detected partial-count coverage, not energy or brightness |
| `foreground_line` | pYIN voiced probability over time | Pitch-extraction evidence, not vocal identity or mix dominance |
| `silences` / `silence_reentries` | Relative dB-floor intervals and separate return evidence | Candidate gaps and algorithmic recovery, not verified listener response |

---

## How to Read the Data

Galdr writes two kinds of evidence: **summary values** and **stream values**.

Summary values (`mean_attention`, `mean_pattern`, `mean_harmonic_pull`, and similar `mean_*` fields) describe tendencies on their own scales. They can orient a timed reading, but track-max-normalized `mean_harmonic_pull` cannot rank absolute motion or dissonance across recordings. They are not the listening experience by themselves. A track can have a high mean value because it stays there for six minutes, or because it repeatedly surges and collapses. The mean tells you where to look; the stream tells you what happened.

Stream values are time-indexed signal-derived samples named for possible listener-state readings. Read the evidence as motion, then test any felt interpretation against audio:

- **rising `attention`** → beat regularity/density is gathering; a listener may feel drawn into the structure
- **stable high `attention`** → beat evidence stays regular and dense; this can support a sense of being carried
- **falling `attention`** → beat evidence thins or becomes irregular; check whether the audio feels like a gap or a different kind of hold
- **high `pattern`** → few detected beat, spectral, or energy disruptions; any felt expectation is an interpretation
- **low `pattern`** → more detected beat, spectral, or energy disruption; check whether it feels like a break
- **positive `pressure`** → pressure is coming forward
- **negative `pressure`** → pressure is releasing
- **negative `surface_balance`** → sustained/harmonic-side energy dominates; identify any voice or drone by listening
- **positive `surface_balance`** → percussive-side energy dominates; identify any strike or drum by listening
- **high `surface_evidence.roughness` / `roughness_state: grained|abrasive`** → the surface is grainy, saturated, noisy, or inharmonic; not automatically heavy
- **high `surface_evidence.band_pressure` / `pressure_state: pressurized`** → low/body-band weight is present; confirm with loudness motion and body evidence before writing that the track feels pressurized
- **high `surface_evidence.punch`** → peak snap rises above local body; confirm with loudness/body context before writing impact, because quiet attacks can be numerically punchy

Events are narrative anchors derived from the stream. Macro events (`attention_arrives`, `motor_capture_arrives`, `surface_hardens`, `weight_arrives`) describe major state changes. Phrase events (`phrase_lifts`, `phrase_drops`, `ornamental_flash`, `section_turns`) describe smaller local gestures inside a stable state. Events are not a checklist to recite. They are signposts for where prose should slow down and listen more closely. Old artifacts with retired event names should be reprocessed rather than dual-interpreted. `pressure_state` at stream top level means building/releasing/sustaining/silence; `surface_evidence.pressure_state` separately means thin/held/pressurized.

The right reading order is:

1. **Start with the summary** — what tendencies does the analysis report, without assigning genre or listener response?
2. **Read the stream around changes** — where do beat, pressure, surface, and return evidence change?
3. **Use events as anchors** — which candidate moments deserve an audio check and language?
4. **Translate relationships, not fields** — combinations suggest readings; listening decides whether they fit.

Examples:

- High `attention` + high `pattern` + steady `pressure` = sustained beat continuity, few detected disruptions, and little pressure motion; a listener may hear an unstrained hold.
- High `attention` + low `pattern` = regular/dense beat evidence alongside detected disruption; whether that contrast grips the listener is an audio reading.
- Negative `surface_balance` + high `overtone_fit` = sustained-side energy plus detected harmonic-slot coverage/closeness; listen before calling this resonance-led experience.
- Falling `pressure` + high `attention` = measured loudness pressure releases while beat continuity remains high; a felt release without losing the thread is possible.
- Detected gap + fast attention-score recovery = relative level falls and beat evidence returns; a musical departure and return is a possible listening description.

Treat field names as implementation labels. In public prose, do not write that a track has “high `mean_foreground_line`” or “a `phrase_drops` event.” Say what the evidence supports: pitch extraction was confident; a phrase-drop candidate appears. Listen before naming a voice, felt impact, or broken expectation.

---

## Interpretation

Reading galdr output is using signal evidence to propose what might happen in a listener’s body and attention. The proposal needs an ear, not just a score.

**Mechanical readout:**
> "attention: 0.974 (high), pattern: 0.964 (high), surface_balance: -0.518 (harmonic dominant), pressure_state: sustaining"

**Possible perceptual description, after listening:**
> "The beat-derived score holds near its peak for over five minutes, and the pattern score records few disruptions. In the audio, that steadiness might become ritual rather than rigidity: a pulse I can surrender to instead of tracking. The sustained side of the mix has weight, while measured pressure holds instead of climbing or collapsing. Whether a voice leads, or another listener feels this same hold, needs listening beyond these fields."

Meaning lives in the relationships between metrics, not individual values.

---

## Advisory Salience Guide

`galdr assemble` may include a **Perceptual salience guide**. This is not another analysis pass and it does not hide data. It is an advisory layer that asks: given all the measured evidence, which forces should probably lead the listening prose?

The guide is factorized so the vocabulary does not flatten different musical situations into one compound label. It has these parts:

- **Primary contract** — a compact dominant listener state: `pocket`, `grid`, `motor_capture`, `field`, `pattern_hold`, or `balanced_listener_state`. These are intentionally small words. They do not imply genre.
- **Secondary contracts** — other contracts that are real but should not necessarily lead the prose. A mass hold can still have metric grid pressure underneath it.
- **Force axes** — reusable primitive descriptors such as body relation, comfort relation, weight, surface, pressure, and grid relation. This is where modifiers like captured/resisted/heavy/sparse/drifting live.
- **Prose hints** — downstream language suggestions such as "tight minimal grid", "mass hold", "braced mass hold", or "force without motor capture". These are not canonical metrics; they are vocabulary aids. `mass hold` means weight, gravity, or section pressure is doing the holding; it does not necessarily mean loudness, metal heaviness, or impact.
- **Headline/supporting/technical/low-confidence forces** — ranked evidence that should stay visible without forcing the prose to headline every technically interesting reading.

This matters because technically interesting structure is not always the felt face of the music. A track can contain metric tension while the dominant experience is body capture by weight or pressure. Ambient music can produce suspicious metric readings from weak pulse evidence; those readings should be named as low-confidence rather than turned into false claims. Conversely, groove music may be technically simple and still perceptually strong because the body is fully settled.

The key rule: do not bake multiple forces into one category when the same axes can explain the track. `motor_capture + mass + resisted` is not the same as `grid + dry + resisted`, even if both have high body capture and low comfort. Keep raw metrics visible, keep axes separable, and let prose choose the human phrase.

---

## Worked Example: Long Ritual Track

7 minutes 6 seconds. The analysis marks an opening 7-second low-level interval relative to this file’s maximum. After sound arrives, the beat-derived attention score stays at `0.000` for 30 seconds. Then between t=30s and t=60s, detected beat continuity rises: the score jumps from `0.000` to `0.974` and holds between 0.96–0.98 for five and a half minutes. That long measured hold can invite a ritual reading, but is not measured resonance or a timer on when a listener locks in.

At the end, seven detected gaps cluster: `1.0s → 1.2s → 0.5s → 0.5s → 1.5s → 1.5s → 9.5s`, with relative depths reaching -80dB. Beat evidence returns after the earlier gaps: the attention score rises above 0.93 each time. If listening confirms that a voice returns and then finally stays away, the sequence can feel like renewed conviction followed by departure. The scores alone establish neither a voice nor anyone’s re-engagement.

As a listening interpretation, the ending need not be a fall. It can be a series of departures and returns where the departures gradually win.

---

## The Question

**What is this music doing to the listener, and how does the music accomplish that?**

The metrics are evidence for candidate readings. The answer is a listening description of attention, body, and time, with its inferences kept distinct from measured signal.


### Metric compatibility (0.7.2 source candidate)

`chroma_motion` is the windowed mean of adjacent smoothed-chroma cosine distances. It is **not** divided by the track maximum. Empty vectors and transitions into/out of silence contribute zero; float32 CQT chroma is promoted to float64 before smoothing and cosine arithmetic, so the dimension-scaled roundoff bound matches the calculation; it is not a perceptual threshold. The local window and hop remain `CHROMA_FLUX_WINDOW_SEC` and `CHROMA_FLUX_HOP_SEC`; the metric measures adjacent-frame displacement averaged over that window, not chord changes per second. Serialized motion values use six decimal places so the small movement in the documented audio controls remains visible; values below that reporting precision still round to zero. Harmony summaries and each stream entry carry `chroma_motion_semantics: absolute_cosine_distance_v1`. Older untagged values were track-max normalized and cannot be compared or ranked with this scale; re-analyze to migrate.

Pressure summary percentages now count the stream `pressure_state` labels over **active, classified** frames only. Frames with a silence state or either silence flag, and unknown states, are excluded from the denominator; if none remain, all three shares are 0%. Old unlabeled stream frames can be classified with the current state thresholds when rebuilding a summary, but old saved summaries/catalog percentages are retained and treated as legacy threshold shares. New summaries carry `pressure_summary_semantics: stream_labels_active_v1`. ARC spans are a separate, coarser classifier: it uses pressure at or beyond ±0.22 (stream states use strict ±0.3), also considers other listener-state dimensions, and coalesces short spans. ARC labels need not reproduce the per-hop shares. Its text and packet provenance distinguish old and new summary scales.
