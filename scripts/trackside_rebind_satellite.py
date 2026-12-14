"""Propose a private imagery registration for a geometrically equivalent reference."""

import argparse
import json
from pathlib import Path

import numpy as np

# Screen for effectively identical geometry. The independent 8 m geographic check still runs.
MAX_REFERENCE_DIFFERENCE_M = 0.5


def _reference(path: Path) -> dict:
    reference = json.loads(path.read_text(encoding="utf-8"))["payload"]
    if reference["provenance"]["data_kind"] != "provider" or not reference["circuit_id"]:
        raise ValueError("Both references must have provider provenance and an identified circuit.")
    return reference


def _line(reference: dict) -> tuple[np.ndarray, np.ndarray]:
    coordinates = np.array(
        [(point["station_m"], point["x_m"], point["y_m"]) for point in reference["line"]]
    )
    length = reference["length_m"]
    if coordinates.shape[0] < 3 or not np.isfinite(length) or length <= 0:
        raise ValueError("Invalid reference length or incomplete line.")
    stations, x, y = coordinates.T
    if (not np.isfinite(coordinates).all() or np.any(np.diff(stations) <= 0)
            or stations[0] != 0 or stations[-1] != length):
        raise ValueError("Reference line must be finite, strictly ordered and cover the full lap.")
    return stations / length, x + 1j * y


def rebind(
    source: dict, target: dict, registration: dict, layout_evidence: str | None,
) -> tuple[dict, float, float]:
    """Use normalized station correspondence only after checking the complete geometry."""
    if (registration["referenceId"], registration["sessionId"]) != (
        source["reference_id"], source["session_id"],
    ):
        raise ValueError("Registration must match the source reference exactly.")
    if source["circuit_id"] != target["circuit_id"]:
        raise ValueError("References have different circuit identities.")
    if source["session_id"] != target["session_id"] and not (layout_evidence or "").strip():
        raise ValueError("Cross-session reuse requires evidence that both sessions used the same layout.")

    source_stations, source_line = _line(source)
    target_stations, target_line = _line(target)
    sampled = np.linspace(0, 1, 4097)
    a = np.interp(sampled, source_stations, source_line)
    b = np.interp(sampled, target_stations, target_line)
    centred = a - a.mean()
    energy = np.vdot(centred, centred).real
    if not np.isfinite(energy) or energy <= 0:
        raise ValueError("Degenerate source geometry.")
    scale_rotation = np.vdot(centred, b - b.mean()) / energy
    scale = float(abs(scale_rotation))
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("Degenerate reference transformation.")
    translation = b.mean() - scale_rotation * a.mean()
    # Residual vectors are linear between consecutive vertices of the combined station grid.
    # The maximum of their Euclidean norm is attained at a vertex of that grid.
    vertices = np.union1d(source_stations, target_stations)
    expected = scale_rotation * np.interp(vertices, source_stations, source_line) + translation
    differences = np.abs(expected - np.interp(vertices, target_stations, target_line))
    max_difference = float(differences.max())
    if not max_difference <= MAX_REFERENCE_DIFFERENCE_M:
        raise ValueError(f"Reference geometry differs by up to {max_difference:.3f} m.")

    ratio = target["length_m"] / source["length_m"]
    result = {
        "sessionId": target["session_id"],
        "referenceId": target["reference_id"],
        "attribution": registration["attribution"],
        **{
            name: [{**point, "stationM": point["stationM"] * ratio} for point in registration[name]]
            for name in ("fit", "check")
        },
    }
    return result, max_difference, scale


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_reference", type=Path)
    parser.add_argument("target_reference", type=Path)
    parser.add_argument("validated_controls", type=Path)
    parser.add_argument("candidate_output", type=Path)
    parser.add_argument("--same-layout-evidence", help="Attributable layout evidence for cross-session reuse.")
    args = parser.parse_args()
    try:
        source = _reference(args.source_reference)
        target = _reference(args.target_reference)
        (registration,) = json.loads(args.validated_controls.read_text(encoding="utf-8"))
        candidate, error, scale = rebind(source, target, registration, args.same_layout_evidence)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        parser.exit(1, f"Reuse rejected: {exc}\n")
    with args.candidate_output.open("x", encoding="utf-8") as stream:
        json.dump([candidate], stream, indent=2)
        stream.write("\n")
    print(f"Candidate for {target['reference_id']}: shape difference {error:.3f} m, scale {scale:.8f}.")
    if source["session_id"] != target["session_id"]:
        print(f"Cross-session layout evidence: {args.same_layout_evidence}")
    print("Run the independent geographic audit before installing this candidate.")


if __name__ == "__main__":
    main()
