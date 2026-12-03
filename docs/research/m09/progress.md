# M09 progress

Working record of the M09 stages, for resuming work safely. The frozen protocol is [`protocol.md`](protocol.md).

| Stage | Status | Record |
|---|---|---|
| M09.1 scope and planning | complete | blueprint delivered (not stored) |
| M09.2 protocol, evidence gate | complete (`dc9e24d`) | `protocol.md` v1.0, `protocol.sha256`, `src/apex/corner_analysis/{contracts,evidence_gate}.py` |
| M09.3 + M09.4 corner phases, cohorts, downstream | complete (backend; see the commit after `8be2d23`) | see below |

## M09.3 + M09.4 (3 December 2026)

**Backend**
- **Shared session:** `session.py`. The M07 backend runs once, and its context is kept in memory (`ComparisonResult.context`). Target-lap integrity is computed once per session, and each registration once per lap.
- **Per-lap corner phases:** `phases.py`.
- **Repeated-lap cohorts:** `cohort.py`, promoted from `scripts/m05_*.py`.
- **Downstream straights:** `downstream.py`.
- **Orchestration:** `pipeline.py`.

**M07 change.** One in-memory field (`ComparisonResult.context`). Outputs are unchanged.

**Frozen M09.2 files.** Unchanged; `scripts/m09_protocol_freeze.py --verify` passes.

**Regression on cached Baku 2026.** The M05 replication mode reproduces the published values exactly:
- all 160 corner verdicts and deltas (11 exceed, out of 156 judged);
- the per-contrast relabelling references;
- every downstream verdict, with T16 +400 m separated and the profile classified "emerges".

**M07 parity.** The deciding-lap values reproduce the published M07 corner tables of Baku 2026 battles A, B and C exactly:
- 1,445 finite values, under every method;
- identical missing-value patterns.

**Baku development run (cache only; development data, no new finding).**
- **Battle A cohort (RUS 8, LEC 7 laps; gate A).** On M07's circuit with M09 gating, 12 contrasts separate under all four methods, all at most conditional. The M05 groups recur (T1 approach, T2 and T15 entry, T16 gear), and T16 +400 m separates again.
- **T11–T12.** It separates at +400 m, a station that M04's zone geometry did not provide; this is a geometry difference, not a contradiction of M05.
- **Battle B cohort (COL 5, BEA 6; gate A).** 13 contrasts separate.
- **Battle C cohort.** Unsupported: BOR has 2 eligible laps (Q1 only), below the M05 pilot minimum of 3.

**Finding during integration.** The Baku deciding laps (RUS 25, LEC 22) are outside the M07 alignment-eligible panel, because of a session-wide track-status code.
- Target-lap integrity is therefore diagnosed per analysed lap, against the unchanged eligible panel (`PreparedSession.target_for`).
- Without that, every location measurement of the deciding laps was "not assessed".

**Not started:** M09.5 (dataset panel, figures) and M09.6.
