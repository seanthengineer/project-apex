/**
 * Web Worker: computes the rig data (the approved car, its exploded pieces,
 * the section drawing and the sidepod decal) off the main thread, so the
 * homepage's logo animation and its destination links never wait on it.
 * Arrays are transferred, not copied.
 */
import { computeRigData, transferables, type RigData } from "./rig";

export type RigRequest = { branding: boolean };
export type RigResponse = { data: RigData; ms: number } | { error: string };

const scope = self as unknown as {
  onmessage: ((e: MessageEvent<RigRequest>) => void) | null;
  postMessage: (message: RigResponse, transfer?: Transferable[]) => void;
};

scope.onmessage = (e) => {
  try {
    const t0 = performance.now();
    const data = computeRigData({ branding: e.data.branding });
    scope.postMessage({ data, ms: performance.now() - t0 }, transferables(data));
  } catch (err) {
    scope.postMessage({ error: err instanceof Error ? err.message : String(err) });
  }
};
