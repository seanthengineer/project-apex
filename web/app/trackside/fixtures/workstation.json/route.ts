import { fixtureResponse } from "@/lib/server/trackside/fixture";

// Synthetic fixture mode only (NEXT_PUBLIC_TRACKSIDE_FIXTURE=1 at build); 404 in every other build.
export function GET() {
  return fixtureResponse();
}
