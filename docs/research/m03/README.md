# M03: Decisive qualifying battle discovery

**Status:**
- Implemented and verified **locally**: the full test suite and Ruff pass (12 Nov 2026).
- **Published:** commit [`5ac2816`](https://github.com/seanthengineer/project-apex/commit/5ac28164969dadc65b86a3085d0b3b9ade5ca777), 12 Nov 2026; [GitHub Actions passed](https://github.com/seanthengineer/project-apex/actions/runs/43217633192) (lint and available automated tests).
- The corrected Q2-cut battle was accepted during review; all six figures were reviewed before publication. Three Baku session tests depend on a local FastF1 cache and skip in CI.
- **Development session:** 2026 Azerbaijan Grand Prix qualifying, Baku.
- **Data:** official timing only (FIA final classification and FastF1 live-timing metadata). **No car or position telemetry was loaded.**
- **Not claimed:** where on the lap any margin arose, or why. M03 identifies battles and the laps that decided them; it does not analyse them.

**Read next:**
- [**Full research report**](report.md): rules, algorithm, validity evidence, results, edge cases and limitations.
- [Engineering decision log](../../decision-log.md): M03 sits under [D-009](../../decision-log.md#d-009-decisive-qualifying-margins-11-november-2026).
- Code: [`src/apex/qualifying/`](../../../src/apex/qualifying/)
- Tests: [`tests/qualifying/`](../../../tests/qualifying/)
- Scripts: [`scripts/m03_battle_discovery.py`](../../../scripts/m03_battle_discovery.py), [`scripts/m03_figures.py`](../../../scripts/m03_figures.py)
- Official-source policy (links and fingerprint; no redistributed timing sheet): [`data/reference/fia/`](../../../data/reference/fia/README.md)

## Why M03 exists

D-009 focuses APEX on qualifying battles at competitive boundaries:
- **A:** pole (Q3 P1 vs P2);
- **B:** the Q3 cut (last through vs first out in Q2);
- **C:** the Q2 cut (last through vs first out in Q1).

Every later corner or section analysis depends on comparing **the right two drivers** and **the exact laps that decided the result**. M03 is that foundation. It is built as a reusable component rather than a Baku script.

## Result in one paragraph

On Baku 2026, M03 identifies:
- **Pole:** Russell vs Leclerc, **837 ms**.
- **Q3 cut:** Colapinto vs Bearman, **92 ms**.
- **Q2 cut:** Lawson vs Bortoleto, **264 ms**.
- **Supplemental:** Leclerc vs Piastri, **1 ms**, approved by the owner.

**Verification:**
- **Classification:** all 88 compared fields agree with FIA Document 51 (positions and the three segment times for 22 drivers).
- **Laps:** each of the 47 official segment times matches exactly one undeleted FastF1 lap. The FIA time of day at which the time was set confirms every match, within 0.31–1.30 s.

**Corrected reference (accepted in review):** the brief originally expected Antonelli vs Bortoleto (295 ms) for the Q2 cut. Antonelli was **15th in Q1**, advanced, then set no Q2 time; that is why he is classified P16 overall. Ranking Q1 on its own times makes **Lawson (Q1 rank 16)** the last driver through.

## Gallery

All figures show **real official timing data** from a **development session**. They contain **no telemetry-derived or modelled quantities**.

### 1. The battles

[![M03-01. Four cards. A: pole, Russell 1:42.526 vs Leclerc 1:43.363, 837 ms. B: Q3 cut, Colapinto 1:44.683 vs Bearman 1:44.775, 92 ms. C: Q2 cut, Lawson 1:45.535 vs Bortoleto 1:45.799, 264 ms, with a note that Antonelli was 15th in Q1 but classified 16th. Supplemental: Leclerc 1:43.363 vs Piastri 1:43.364, 1 ms. Each card shows segment ranks, final positions, FastF1 lap numbers, the positive official margin and the negative APEX signed ΔT, status confirmed and lap evidence.](figures/m03_01_battle_overview.png)](figures/m03_01_battle_overview.png)

Each card shows:
- the two drivers and their official times;
- their segment rank and final position;
- the matched FastF1 lap;
- the lap-evidence grade.

**The margin appears with two labels:**
- **Official margin = T_behind − T_ahead**, always positive (for example, +837 ms).
- **APEX signed ΔT = T_A − T_B**, where A is the higher-ranked driver. It has the same magnitude with a negative sign (−837 ms); a positive value would mean A is slower.

### 2. Margins on an honest scale

[![M03-02. Horizontal bars of the four margins on a 0 to 900 ms linear axis (837, 264, 92, 1 ms), beside a 0 to 10 ms zoom where the 1 ms bar is visible and the other three bars are cut at 10 ms and marked with arrows. A grey band marks the 1 ms timing resolution.](figures/m03_02_margin_comparison.png)](figures/m03_02_margin_comparison.png)

The margins span three orders of magnitude. Both panels are linear: a full-range panel and a 0–10 ms zoom. In the zoom, bars that exceed the range are cut and labelled with their true values. The **1 ms** P2–P3 gap equals the published timing resolution.

### 3. Each segment ranked on its own times

[![M03-03. Three ladders for Q1 (22 drivers), Q2 (16) and Q3 (10): dots show each timed driver's gap to the segment's fastest time, blue for advanced and orange for eliminated, with dashed advancement cuts after Q1 rank 16 and Q2 rank 10. Battle drivers are ringed and are the only ones labelled with exact times. Antonelli is shown 15th in Q1. His missing Q2 time is stated in a note below the Q2 axis, not plotted.](figures/m03_03_classification_ladders.png)](figures/m03_03_classification_ladders.png)

This is the core rule of M03 made visible. Q1 is ranked on Q1 times, Q2 on Q2 times, and so on. The final classification position is never used as a substitute. Antonelli shows why this matters: 15th in Q1, no Q2 time, final P16.
- **A missing time is never plotted.** It would otherwise look like a zero gap, so it is listed below the axis instead.
- **Exact times appear only for battle drivers.** Other drivers are shown by rank and relative gap, so the figure does not reproduce the full official classification.

### 4. The two advancement boundaries

[![M03-04. Two lollipop charts of official times relative to the last driver advancing. Q1 to Q2: Lawson at 0, Bortoleto +264 ms, Hulkenberg +385 ms; above, Antonelli −31 ms and Lindblad −154 ms. Q2 to Q3: Colapinto at 0, Bearman +92 ms, Lawson +177 ms; above, Sainz −54 ms.](figures/m03_04_advancement_boundaries.png)](figures/m03_04_advancement_boundaries.png)

Neighbouring drivers are shown relative to the last driver through each cut. These are exact differences of official times. Exact official times are printed only for the two battle drivers in each panel.

### 5. Lap selection and validity evidence

[![M03-05. Top: lap timeline for the seven battle drivers across Q1, Q2 and Q3, with valid laps, deleted laps (crosses) and the selected laps (stars) labelled with FastF1 lap number and time. Middle: histogram of FastF1 lap end minus FIA time of day for all 47 official segment times, between 0.31 and 1.30 s, with a note that this supports lap identification only. Bottom: evidence table for the seven selected laps, including deletion status, track status, tyre and race-control notes, among them a stewards' review of Lawson's lap.](figures/m03_05_lap_selection_evidence.png)](figures/m03_05_lap_selection_evidence.png)

Each official time is matched to exactly one undeleted FastF1 lap by exact lap time. The time of day printed on the FIA classification then cross-checks **which lap** set the time.

**What the 0.31–1.30 s offsets do and do not show.** They support lap identification. They do **not** establish millisecond synchronisation between the official and telemetry clocks:
- FIA times of day are whole seconds;
- without telemetry, the FastF1 clock is anchored to race control only to about ±1 s.

The official lap times themselves are exact.

**Evidence table (text version):**

| Driver (battle) | Segment · FastF1 lap | Official time | FIA time of day → lap end | Deleted (RC / FastF1) | Notes during the lap |
|---|---|---|---|---|---|
| RUS (A) | Q3 · 25 | 1:42.526 | 17:03:59 → 17:04:00 (+1.18 s) | no / no | yellow, marshal sectors 4–5; ended after chequered flag |
| LEC (A, S) | Q3 · 22 | 1:43.363 | 17:04:43 → 17:04:43 (+0.96 s) | no / no | yellow, marshal sectors 4–5; ended after chequered flag |
| PIA (S) | Q3 · 21 | 1:43.364 | 17:04:47 → 17:04:47 (+0.88 s) | no / no | yellow, marshal sectors 4–5; ended after chequered flag |
| COL (B) | Q2 · 14 | 1:44.683 | 16:44:56 → 16:44:57 (+1.30 s) | no / no | yellow, marshal sectors 2–3; ended after chequered flag |
| BEA (B) | Q2 · 15 | 1:44.775 | 16:39:14 → 16:39:14 (+0.84 s) | no / no | none |
| LAW (C) | Q1 · 9 | 1:45.535 | 16:23:09 → 16:23:09 (+0.87 s) | no / no | yellow, marshal sectors 4, 5, 14, 15; double yellow, marshal sector 5; ended after chequered flag; **stewards: yellow-flag infringement noted, no further investigation** |
| BOR (C) | Q1 · 5 | 1:45.799 | 16:14:21 → 16:14:21 (+0.55 s) | no / no | none |

All seven laps were on soft tyres. Times of day are circuit local (UTC+4) and lap ends are truncated to the second. Lap numbers use FastF1 numbering; race control numbers each lap one higher.

**Lawson's deciding Q1 lap:**
- a yellow-flag infringement was noted during the lap;
- the stewards reviewed it and took no further action, so the lap stands.

**Final Q3 laps:** all were completed after the chequered flag, with yellows showing in marshal sectors 4–5.

### 6. Context: how close were these battles?

[![M03-06. Dot strips of every adjacent-rank gap in Q1, Q2 and Q3 on a log millisecond axis, with medians 121, 79.5 and 186 ms. Battle gaps are highlighted: S LEC–PIA 1 ms (Q3), B COL–BEA 92 ms (Q2), C LAW–BOR 264 ms (Q1), A RUS–LEC 837 ms (Q3), the largest gap in Q3.](figures/m03_06_gap_context.png)](figures/m03_06_gap_context.png)

These are adjacent-rank official timing gaps, **not corner-time estimates**. A log scale is used because the gaps span 1–1000 ms. Within this one session:
- the pole margin is the largest gap in Q3;
- the P2–P3 gap is among the smallest.

## Preserved results

These are reduced tables: battle-level values and derived evidence only. Reuse rights for the official timing sheet are not established, so the repository does **not** contain:
- the complete segment classification;
- the full set of lap times;
- the full set of FIA set times.

| File | Contents |
|---|---|
| [`results/battles.csv`](results/battles.csv), [`battles.json`](results/battles.json) | Battle summary: drivers, ranks, official times, exact margins, ΔT, status, issues, and the lap evidence (JSON) |
| [`results/selected_laps.csv`](results/selected_laps.csv) | The eight battle laps (seven distinct): FastF1 lap number, start/end UTC, FIA set-time check, deletion flags, track status, race-control flags and steward notes, tyre, official sector times |
| [`results/lap_match_summary.csv`](results/lap_match_summary.csv) | Match status and set-time check for all 47 official segment times (no times) |
| [`results/lap_validity_audit.csv`](results/lap_validity_audit.csv) | All 373 FastF1 laps: race-control vs FastF1 deletion status and conflicts (no lap times) |
| [`results/race_control_deletions.csv`](results/race_control_deletions.csv) | The 22 deletions, matched to laps by incident time, with lap-number offsets |
| [`results/classification_crosscheck_summary.csv`](results/classification_crosscheck_summary.csv) | FastF1 vs FIA Doc 51: fields compared and agreeing |
| [`results/segment_conditions.csv`](results/segment_conditions.csv), [`steward_notes.csv`](results/steward_notes.csv) | Weather, track status and flag counts per segment; incident messages |
| [`results/reference_check.csv`](results/reference_check.csv) | Brief's original expected battles vs computed (the corrected Q2 cut) |
| [`results/provenance.json`](results/provenance.json) | FastF1 version, session keys, clock anchoring, cross-check counts, FIA document fingerprint, regulation issue |

**Not preserved:**
- the FastF1 cache (third-party, regenerable);
- the FIA PDF and any transcription of it. Only a [link and SHA-256 fingerprint](../../../data/reference/fia/README.md) and the minimal [battle benchmark](../../../tests/qualifying/data/baku2026_benchmark.json) are kept.

**Figures.** Exact official times are printed only for battle drivers (M03-01 to M03-05). Other drivers appear as segment ranks and relative gaps, in M03-03, M03-04 and M03-06.

## Reproduce

```powershell
python -m pytest -q
python scripts/m03_battle_discovery.py     # about 1 min from cache; downloads Baku Q metadata only if absent
                                           # FIA cross-check runs only with a local transcription
python scripts/m03_figures.py              # figures from the saved tables
```

See [report §11](report.md#11-reproducibility).
