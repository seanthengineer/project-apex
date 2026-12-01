"""Claim-level evidence qualification (APEX evidence governance specification v1.0, M08A).

Four independent qualification dimensions are recorded for every claim:

  software verification     does the code compute what it says, reproducibly?
  measurement qualification is each measurement fit for the stated analytical use?
  research inference        what did the pre-registered test conclude (PASS, FAIL,
                            INCONCLUSIVE, NOT EVALUABLE, NOT RESOLVED, ...)?
  application eligibility   what may a downstream interface present, and how?

Eligibility is derived, never asserted: `authorize` combines a claim's class, its recorded
statuses and the open concerns that reach it through its dependencies (dependency-local
restriction, not milestone-wide closure). Pure Python; no FastF1 or scipy.

Modules
  model          enums and dataclasses (the typed evidence contract)
  registry       JSON registry loader with referential checks
  authorize      the eligibility rules
  communication  the evidence-to-communication contract (downstream read-only consumers)
  numeric        numerical-equivalence verification with justified tolerances
"""
