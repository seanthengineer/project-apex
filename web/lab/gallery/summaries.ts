/**
 * One- or two-sentence card descriptions for the Research Lab gallery
 * prototype: what a visitor finds inside each chapter.
 *
 * Every figure restates the chapter record named beside it (research/<id>/
 * README.md); nothing here may be stronger than that record. Public copy
 * rule: no em dashes. If the prototype is approved, these move into the
 * chapter registry (lib/milestones.ts).
 */
export const SUMMARIES: Record<string, string> = {
  // research/m01/README.md: Suzuka 2025, 0.012 s, channels, no location or cause established.
  m01: "Verstappen and Norris at Suzuka 2025, 12 ms apart, compared through speed, throttle, brake and gear, and why public telemetry alone could not place the gap.",
  // research/m02/README.md: registration methods, synthetic known answers, Method D beat E-path on withheld lines.
  m02: "How to put two laps on the same metre of circuit. Alignment methods tested on synthetic known answers and real timing lines, where the simpler method won.",
  // research/m03/README.md: rules-aware battle discovery, Baku 2026, official classification only.
  m03: "Which laps settled pole and the knockout cuts. Battles found from the official classification, segment by segment, with Baku 2026 as the first case.",
  // research/m04/README.md: RUS vs LEC, 837 ms, shared reference, local timing mostly unresolved.
  m04: "Russell's pole lap against Leclerc's, 837 ms apart at Baku, mapped corner by corner from braking to the following straight. Most local timing stays unresolved.",
  // research/m05/README.md: 8 RUS and 7 LEC laps, 11 of 156 contrasts, all ten zone times unresolved.
  m05: "Fifteen Baku laps test which differences persist: 11 of 156 contrasts separate on every lap, and every zone time stays unresolved.",
  // research/m06/README.md: 12 circuits, K0 61.5 ms vs Method D 91.1 ms circuit-weighted RMS, validation blocked.
  m06: "Twelve circuits score how well registration rebuilds official sector times. Candidate K0 cuts the error from 91.1 to 61.5 ms; validation remains blocked.",
  // research/m07/README.md: FIA-verified backend, 20 sessions, 36 of 41 complete (87.8 %) against 90 %.
  m07: "One backend turns a season and a Grand Prix into its three decisive battles, checked against the FIA classification. 36 of 41 eligible battles complete, short of the 90% target.",
  // research/m08/README.md: position-feed screen, frozen evaluation on six unopened sessions, R0 unresolved.
  m08: "Can the circuit reference and the official timing labels be trusted? A position-feed fault screen and a frozen test on six unopened circuits; the label question stays open.",
  // research/m08a/README.md: claim-level governance, 41 registered findings, M08 verdicts unchanged.
  m08a: "Every finding qualified by the evidence it depends on: a registry of 41 claims, each with its own eligibility. M08's verdicts are unchanged.",
  // research/m09/README.md: six-phase backend, evidence gate, 6 sessions, 18 battles, H1 and H2 associations, H3 not evaluable.
  m09: "A six-phase corner backend with an evidence gate, run on six sessions and 18 battles. Two pre-registered hypotheses hold as associations; the third is not evaluable.",
  // lib/milestones.ts (M10) and docs/m10/implementation-roadmap.md.
  m10: "This website: Trackside lap comparison and the Research Lab, built so the research can be explored without being overstated.",
};
