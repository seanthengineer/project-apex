import { proxyTrackside } from "@/lib/server/trackside/proxy";

type Context = { params: Promise<{ path: string[] }> };

async function handle(request: Request, context: Context) {
  return proxyTrackside(request, (await context.params).path);
}

export { handle as GET, handle as POST, handle as DELETE };
