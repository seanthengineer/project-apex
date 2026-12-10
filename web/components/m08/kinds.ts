/**
 * M08 vocabularies shared by the server facts (facts.ts) and the client
 * instruments (Detection.tsx, Absorption.tsx, Registry.tsx). No server import,
 * so a client component can use the values.
 */

/** The three position screens and their union, as M08 names them. */
export const SCREENS = ["anchor", "kinematic", "consensus", "combined"] as const;
export type Screen = (typeof SCREENS)[number];

/** The four planted fault types (src/apex/integrity/position.py, FAULTS). */
export const FAULTS = ["spike", "run", "drift", "timewarp"] as const;
export type Fault = (typeof FAULTS)[number];

/** Methods whose absorption of a label error was fitted; D-leak is the deliberately leaky control. */
export const METHODS = ["K0", "D", "K0-LO", "D-LO", "D-leak"] as const;
export type Method = (typeof METHODS)[number];
export type Panel = "development" | "prospective";

/** M08A eligibility, in the order the registry presents it. */
export const ELIGIBILITY = ["supported", "conditional", "exploratory", "prohibited"] as const;
export type Eligibility = (typeof ELIGIBILITY)[number];
