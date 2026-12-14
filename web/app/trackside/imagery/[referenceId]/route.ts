import { getSatelliteRegistration } from "@/lib/server/trackside/satellite-registration";

export async function GET(request: Request, context: { params: Promise<{ referenceId: string }> }) {
  return getSatelliteRegistration(request, (await context.params).referenceId);
}
