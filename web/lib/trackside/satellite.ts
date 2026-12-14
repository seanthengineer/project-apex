import type { Reference } from "./contract";
import { stationToXY, type Projector } from "./geometry";

const RADIUS_M = 6378137;
const WORLD_WIDTH_M = 2 * Math.PI * RADIUS_M;
const MAX_LATITUDE = 85.05112878;
const MAX_ERROR_M = 8;
const MAX_TILES = 25;
const TILE_ENDPOINT = "https://ibasemaps-api.arcgis.com/arcgis/rest/services/World_Imagery/MapServer/tile";
const WAYBACK_ENDPOINT = "https://wayback.maptiles.arcgis.com/arcgis/rest/services/World_Imagery/WMTS/1.0.0/default028mm/MapServer/tile";

type Point = { x: number; y: number };
type Control = { local: Point; mercator: Point; groundScale: number };
type Similarity = { a: number; b: number; east: number; north: number };
type Matrix = [number, number, number, number, number, number];

type RegistrationResiduals = {
  fitRmsM: number;
  checkErrorsM: number[];
  checkMaxM: number;
  accepted: boolean;
};

export type SatelliteTile = { column: number; row: number; level: number; href: string };

export type SatellitePlan = {
  attribution: string;
  attributionHref: string;
  fitRmsM: number;
  checkMaxM: number | null;
  origin: [number, number];
  matrix: Matrix;
  tiles: SatelliteTile[];
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function readRegistration(json: string, reference: Reference) {
  let parsed: unknown;
  try {
    parsed = JSON.parse(json);
  } catch {
    return null;
  }
  if (!Array.isArray(parsed)) return null;
  const registrations = parsed.filter((entry): entry is Record<string, unknown> =>
    isRecord(entry) && entry.sessionId === reference.session_id && entry.referenceId === reference.reference_id,
  );
  return registrations.length === 1 ? registrations[0] : null;
}

function readControls(value: unknown, minPoints: number, reference: Reference): Control[] | null {
  if (!Array.isArray(value) || value.length < minPoints || value.length > 64) return null;
  const controls: Control[] = [];
  for (const entry of value) {
    if (!isRecord(entry)) return null;
    const { stationM, latitude, longitude, source } = entry;
    if (!isFiniteNumber(stationM) || stationM < 0 || stationM >= reference.length_m ||
        !isFiniteNumber(latitude) || Math.abs(latitude) >= MAX_LATITUDE ||
        !isFiniteNumber(longitude) || longitude < -180 || longitude >= 180 ||
        typeof source !== "string" || !source.trim()) return null;

    const local = stationToXY(reference.line, stationM, reference.length_m);
    if (!local || !Number.isFinite(local.x) || !Number.isFinite(local.y)) return null;
    const latRad = latitude * Math.PI / 180;
    controls.push({
      local,
      mercator: {
        x: longitude * Math.PI / 180 * RADIUS_M,
        y: Math.log(Math.tan(Math.PI / 4 + latRad / 2)) * RADIUS_M,
      },
      groundScale: Math.cos(latRad),
    });
  }
  return controls;
}

function spread(points: Iterable<Point>): number {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const { x, y } of points) {
    minX = Math.min(minX, x);
    minY = Math.min(minY, y);
    maxX = Math.max(maxX, x);
    maxY = Math.max(maxY, y);
  }
  return Math.hypot(maxX - minX, maxY - minY);
}

function separated(controls: Control[]): boolean {
  return controls.every(({ local }, i) => controls.slice(0, i).every(({ local: other }) =>
    Math.hypot(local.x - other.x, local.y - other.y) > MAX_ERROR_M,
  ));
}

function centroid(points: Point[]): Point {
  const sum = points.reduce((acc, p) => ({ x: acc.x + p.x, y: acc.y + p.y }), { x: 0, y: 0 });
  return { x: sum.x / points.length, y: sum.y / points.length };
}

function fitSimilarity(controls: Control[]): Similarity | null {
  const localCentre = centroid(controls.map(({ local }) => local));
  const mercatorCentre = centroid(controls.map(({ mercator }) => mercator));
  let xx = 0;
  let xy = 0;
  let yy = 0;
  let dot = 0;
  let cross = 0;
  for (const { local, mercator } of controls) {
    const x = local.x - localCentre.x;
    const y = local.y - localCentre.y;
    const u = mercator.x - mercatorCentre.x;
    const v = mercator.y - mercatorCentre.y;
    xx += x * x;
    xy += x * y;
    yy += y * y;
    dot += x * u + y * v;
    cross += x * v - y * u;
  }
  const energy = xx + yy;
  // A nearly collinear set can match the fitted points while leaving rotation poorly checked.
  if (!(xx * yy - xy * xy > 0.001 * energy ** 2)) return null;
  const a = dot / energy;
  const b = cross / energy;
  if (!(a * a + b * b > 0)) return null;
  return {
    a,
    b,
    east: mercatorCentre.x - a * localCentre.x + b * localCentre.y,
    north: mercatorCentre.y - b * localCentre.x - a * localCentre.y,
  };
}

function groundError({ a, b, east, north }: Similarity, { local, mercator, groundScale }: Control): number {
  return Math.hypot(east + a * local.x - b * local.y - mercator.x,
    north + b * local.x + a * local.y - mercator.y) * groundScale;
}

function tileMatrix(fit: Similarity, projector: Projector, count: number): Matrix {
  const { a, b, east, north } = fit;
  const step = WORLD_WIDTH_M / count / (a * a + b * b);
  const columnAtOrigin = count * (0.5 + east / WORLD_WIDTH_M);
  const rowAtOrigin = count * (0.5 - north / WORLD_WIDTH_M);
  // Derive the basis around the circuit's local origin to avoid cancelling world-scale coordinates.
  const [x, y] = projector.toScreen(0, 0);
  const [rightX, rightY] = projector.toScreen(a * step, -b * step);
  const [downX, downY] = projector.toScreen(-b * step, -a * step);
  const colX = rightX - x;
  const colY = rightY - y;
  const rowX = downX - x;
  const rowY = downY - y;
  return [colX, colY, rowX, rowY,
    x - colX * columnAtOrigin - rowX * rowAtOrigin,
    y - colY * columnAtOrigin - rowY * rowAtOrigin];
}

function boundedTiles(fit: Similarity, projector: Projector, key: string, archiveRelease?: number) {
  const { w, h } = projector.box;
  for (let level = 17; level >= 14; level--) {
    const count = 2 ** level;
    const matrix = tileMatrix(fit, projector, count);
    if (!matrix.every(Number.isFinite)) return null;
    const [a, b, c, d, e, f] = matrix;
    const determinant = a * d - b * c;
    if (determinant === 0 || !Number.isFinite(determinant)) return null;
    const corners = [[0, 0], [w, 0], [w, h], [0, h]].map(([x, y]) => ({
      column: (d * (x - e) - c * (y - f)) / determinant,
      row: (-b * (x - e) + a * (y - f)) / determinant,
    }));
    const cols = corners.map(({ column }) => column);
    const rows = corners.map(({ row }) => row);
    const left = Math.floor(Math.min(...cols));
    const right = Math.ceil(Math.max(...cols));
    const top = Math.floor(Math.min(...rows));
    const bottom = Math.ceil(Math.max(...rows));
    if (left < 0 || right > count || top < 0 || bottom > count) return null;
    const tileCount = (right - left) * (bottom - top);
    if (!(tileCount > 0 && tileCount <= MAX_TILES)) continue;

    const origin: [number, number] = [left, top];
    // Place the SVG images in this small local grid to avoid paint-time precision loss.
    const localMatrix: Matrix = [a, b, c, d, a * left + c * top + e, b * left + d * top + f];
    const tiles: SatelliteTile[] = [];
    for (let row = top; row < bottom; row++) {
      for (let column = left; column < right; column++) {
        tiles.push({
          level, row, column,
          href: archiveRelease === undefined
            ? `${TILE_ENDPOINT}/${level}/${row}/${column}?token=${encodeURIComponent(key)}&blankTile=false`
            : `${WAYBACK_ENDPOINT}/${archiveRelease}/${level}/${row}/${column}`,
        });
      }
    }
    return { origin, matrix: localMatrix, tiles };
  }
  return null;
}

function evaluateRegistration(reference: Reference, registrationsJson: string) {
  if (reference.provenance.data_kind !== "provider" || reference.line.length < 2) return null;
  const registration = readRegistration(registrationsJson, reference);
  if (!registration || typeof registration.attribution !== "string" || !registration.attribution.trim()) return null;
  if (registration.classification !== undefined && registration.classification !== "precision") return null;
  const fit = readControls(registration.fit, 3, reference);
  const check = readControls(registration.check, 1, reference);
  const referenceSpread = spread(reference.line.map(({ x_m, y_m }) => ({ x: x_m, y: y_m })));
  if (!fit || !check || !separated([...fit, ...check]) ||
      !(spread(fit.map(({ local }) => local)) >= 0.4 * referenceSpread)) return null;

  const similarity = fitSimilarity(fit);
  if (!similarity) return null;
  const fitRmsM = Math.sqrt(fit.reduce((sum, point) => sum + groundError(similarity, point) ** 2, 0) / fit.length);
  const checkErrorsM = check.map((point) => groundError(similarity, point));
  const checkMaxM = Math.max(...checkErrorsM);
  const residuals: RegistrationResiduals = {
    fitRmsM, checkErrorsM, checkMaxM,
    accepted: fitRmsM <= MAX_ERROR_M && checkMaxM <= MAX_ERROR_M,
  };
  return { similarity, residuals, attribution: registration.attribution.trim(), archiveRelease: undefined };
}

export function hasVisualAgreement(p95M: number, maxM: number, reviewedPavement?: unknown) {
  if (!(p95M >= 0 && maxM >= p95M)) return false;
  if ((p95M <= 6 && maxM <= 16) || (p95M <= 8 && maxM <= 10)) return true;
  if (!isRecord(reviewedPavement)) return false;
  const { evidence, p95LimitM, maxLimitM } = reviewedPavement;
  return typeof evidence === "string" && Boolean(evidence.trim()) &&
    isFiniteNumber(p95LimitM) && isFiniteNumber(maxLimitM) &&
    p95M <= p95LimitM && p95LimitM <= 10 && maxM <= maxLimitM && maxLimitM <= 17;
}

function evaluateVisualRegistration(reference: Reference, registrationsJson: string) {
  if (reference.provenance.data_kind !== "provider" || reference.line.length < 2) return null;
  const registration = readRegistration(registrationsJson, reference);
  if (!registration || registration.classification !== "visual" ||
      typeof registration.attribution !== "string" || !registration.attribution.trim()) return null;
  const archiveRelease = registration.archiveRelease;
  if (archiveRelease !== undefined &&
      (typeof archiveRelease !== "number" || !Number.isSafeInteger(archiveRelease) || archiveRelease <= 0)) return null;
  const evidence = registration.visualEvidence;
  if (!isRecord(evidence) || evidence.accepted !== true ||
      (evidence.automatedLayout !== true &&
        (typeof evidence.browserReview !== "string" || !evidence.browserReview.trim())) ||
      !isFiniteNumber(evidence.p95M) || !isFiniteNumber(evidence.maxM) ||
      !hasVisualAgreement(evidence.p95M, evidence.maxM, evidence.reviewedPavement)) return null;
  const fit = readControls(registration.fit, 8, reference);
  const refSpread = spread(reference.line.map(({ x_m, y_m }) => ({ x: x_m, y: y_m })));
  if (!fit || !separated(fit) || spread(fit.map(({ local }) => local)) < 0.8 * refSpread) return null;
  const similarity = fitSimilarity(fit);
  if (!similarity) return null;
  const scale = Math.hypot(similarity.a, similarity.b) *
    fit.reduce((sum, point) => sum + point.groundScale, 0) / fit.length;
  if (!(scale >= 0.95 && scale <= 1.05)) return null;
  const fitRmsM = Math.sqrt(fit.reduce((sum, p) => sum + groundError(similarity, p) ** 2, 0) / fit.length);
  if (!(fitRmsM <= 6)) return null;
  return { similarity, fitRmsM, checkMaxM: null, attribution: registration.attribution.trim(), archiveRelease };
}

/** Report per-point ground errors through the browser's registration gate, without a tile credential. */
export function measureSatelliteRegistration(reference: Reference, registrationsJson: string): RegistrationResiduals | null {
  return evaluateRegistration(reference, registrationsJson)?.residuals ?? null;
}

/** Register decorative imagery over the original provider geometry. */
export function makeSatellitePlan(
  reference: Reference,
  projector: Projector,
  apiKey: string | undefined,
  registrationsJson: string | undefined,
): SatellitePlan | null {
  if (!registrationsJson) return null;
  const precision = evaluateRegistration(reference, registrationsJson);
  const registration = precision?.residuals.accepted
    ? { ...precision, ...precision.residuals }
    : evaluateVisualRegistration(reference, registrationsJson);
  if (!registration) return null;
  const key = apiKey ?? "";
  if (registration.archiveRelease === undefined && !/^[A-Za-z0-9._~-]{8,2048}$/.test(key)) return null;
  const { fitRmsM, checkMaxM } = registration;
  const coverage = boundedTiles(registration.similarity, projector, key, registration.archiveRelease);
  const attributionHref = registration.archiveRelease === undefined
    ? "https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9"
    : "https://livingatlas.arcgis.com/wayback/";
  return coverage && { ...coverage, attribution: `Powered by Esri · ${registration.attribution}`, attributionHref, fitRmsM, checkMaxM };
}
