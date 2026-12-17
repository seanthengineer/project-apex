// Runs once before the server handles requests: a public deployment with an unsafe or incomplete
// Trackside configuration refuses to start instead of failing request by request. Next logs an
// error thrown here and keeps serving, so the process exits explicitly.
export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  const { assertTracksideConfiguration } = await import("./lib/server/trackside/access");
  try {
    assertTracksideConfiguration();
  } catch (error) {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  }
}
