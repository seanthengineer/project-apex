type Anchor = { x: number; y: number; dx: number; dy: number; width: number; height: number; offset: number };
type Box = { x: number; y: number; width: number; height: number };

function overlap(a: Box, b: Box): number {
  return Math.max(0, Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x))
    * Math.max(0, Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y));
}

/** Place labels in screen pixels at rest. Centres move; station anchors stay on the reference. */
export function placeCircuitLabels(anchors: Anchor[], scale: number, width: number, height: number) {
  const bounds = { x: 4, y: 4, width: width - 8, height: height - 8 };
  const placed: Box[] = [];
  return anchors.map(({ x, y, dx, dy, width, height, offset }) => {
    let best = { x: dx * offset, y: dy * offset };
    let least = Infinity;
    let bestBox: Box | null = null;
    for (const outward of [0, 10, 20, 32, 46]) {
      for (const tangent of [0, -12, 12, -24, 24, -38, 38]) {
        const cx = dx * (offset + outward) - dy * tangent;
        const cy = dy * (offset + outward) + dx * tangent;
        const box = { x: x * scale + cx - width / 2, y: y * scale + cy - height / 2, width, height };
        const clipped = width * height - overlap(box, bounds);
        const occupied = placed.reduce((sum, other) => sum + overlap(box, other), 0);
        const score = 4 * clipped + 3 * occupied + 0.8 * outward + Math.abs(tangent);
        if (score >= least) continue;
        least = score;
        bestBox = box;
        best = { x: cx, y: cy };
      }
    }
    if (bestBox) placed.push(bestBox);
    return best;
  });
}
