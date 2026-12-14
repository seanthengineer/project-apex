import type { Measurement } from "@/lib/trackside/contract";
import { UNAVAILABLE } from "@/lib/trackside/format";
import { isApproximate, recordReading } from "@/lib/trackside/observations";
import type { PairReading } from "@/lib/trackside/observations";

export const MISSING_READING = "–";

function Approximate() {
  return <span role="img" aria-label="Approximate"> ≈</span>;
}

export function ObservationReading({ record }: { record: Measurement | null }) {
  const value = recordReading(record);
  if (value === UNAVAILABLE) return MISSING_READING;
  return <>{value}{isApproximate(record) && <Approximate />}</>;
}

export function DifferenceReading({ result }: { result: PairReading }) {
  if (result.kind === "unavailable") return MISSING_READING;
  if (result.kind === "within") return "No clear difference";
  if (result.kind !== "exploratory") return result.text;
  const [value, note] = result.text.split(". ", 2);
  return <>{value}<Approximate />{note && <small>Direction is uncertain.</small>}</>;
}
