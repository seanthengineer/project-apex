"""One prepared qualifying session shared by every M09 component (protocol section G).

The session is prepared ONCE by the M07 backend (apex.comparison.run_qualifying_comparison):
FastF1 access through its adapter and the validation firewall, M03 battle discovery, M05
cleaning before registration (LapStore), and per battle the circuit reference, zones and the
deciding-lap pair analysis. M09 keeps that context in memory and adds, lazily and once each:

  target    M08A target-lap integrity (label-free diagnostics) for EVERY alignment-eligible
            lap of the session, each judged against the others (the M08A population)
  stations  registered car-sample stations of a lap on a battle's circuit, per method
            (the deciding laps reuse the M07 pair registration; nothing is registered twice)

No FastF1 import here: there is no second acquisition path.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from apex.comparison.contracts import BattleResult, ComparisonResult
from apex.corners.registration import DEFAULT_CONFIG, METHODS, car_stations, register_all

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUTPUT = ROOT / "outputs" / "generated" / "m09"


def session_id(year: int, event: str) -> str:
    """Registry form of a session (M08A registry), e.g. 2026_Azerbaijan_Grand_Prix."""
    return f"{int(year)}_{str(event).strip().replace(' ', '_')}"


class SessionNotPrepared(RuntimeError):
    """The M07 backend rejected the session (firewall, data, discovery)."""


@dataclass
class PreparedSession:
    result: ComparisonResult
    _target: dict | None = field(default=None, repr=False)
    _stations: dict = field(default_factory=dict, repr=False)
    cache: dict = field(default_factory=dict, repr=False)  # per-lap tables shared by components

    # ---- identity and shared M07 objects
    @property
    def year(self) -> int:
        return int(self.result.request.year)

    @property
    def event(self) -> str:
        return str(self.result.session.get("event", self.result.request.event))

    @property
    def session_id(self) -> str:
        return session_id(self.year, self.event)

    @property
    def context(self) -> dict:
        return self.result.context

    @property
    def store(self):
        return self.context["store"]

    @property
    def discovery(self):
        return self.context["disc"]

    def battle(self, key: str) -> BattleResult:
        return self.result.battle(key)

    def analysis(self, key: str):
        """The M07 BattleAnalysis of a battle, or None if the battle was not analysed."""
        return self.battle(key).analysis

    # ---- lazily computed, shared intermediates
    def _panel(self) -> list:
        el = self.store.eligibility
        keys = [(r.driver, int(r.lap_number)) for r in el[el.eligible].itertuples()]
        return [k for k in keys if k in self.store.laps]

    def target(self) -> dict:
        """(driver, lap) -> TargetLapIntegrity for every alignment-eligible lap (the M08A
        population, each lap judged against the others; computed once). Only the label-free
        fields may influence eligibility (evidence_gate)."""
        if self._target is None:
            from apex.integrity.target import target_lap_integrity
            keys = self._panel()
            res = target_lap_integrity([self.store.laps[k].raw for k in keys]) if keys else []
            self._target = dict(zip(keys, res))
        return self._target

    def target_for(self, key):
        """Target-lap integrity of any analysed lap. A lap outside the eligible panel (for
        example a deciding lap that M07 alignment eligibility drops for a session-wide track
        status code) is judged against the same panel, alone, so the panel is unchanged."""
        tgt = self.target()
        if key in tgt or key not in self.store.laps:
            return tgt.get(key)
        ck = ("target", key)
        if ck not in self.cache:
            from apex.integrity.target import target_lap_integrity
            raws = [self.store.laps[k].raw for k in self._panel()]
            self.cache[ck] = target_lap_integrity(raws + [self.store.laps[key].raw])[-1]
        return self.cache[ck]

    def stations(self, battle: str, key) -> dict:
        """{method: car-sample stations} of the cleaned lap `key` on the battle's circuit."""
        ck = (battle, key)
        if ck not in self._stations:
            ba = self.analysis(battle)
            pa = ba.pair
            for role, tel in pa.tel.items():           # deciding laps: M07 registration
                k = (str(tel.meta.get("driver")), int(tel.meta.get("lap_number")))
                self._stations.setdefault((battle, k), pa.stations[role])
            if ck not in self._stations:
                self._stations[ck] = register_lap(self.store.laps[key], ba.circuit)
        return self._stations[ck]


def register_lap(tel, circuit) -> dict:
    """{method: car-sample stations} of a cleaned lap on a circuit (as atlas.analyse_pair)."""
    tracks = register_all(tel, circuit.ref, circuit.lines, METHODS, DEFAULT_CONFIG)
    return {m: car_stations(tracks[m], tel, DEFAULT_CONFIG.lag) for m in METHODS}


def prepare_session(year: int, event, battle: str = "all", *, output_dir: Path | None = None,
                    position_screen: bool = False, session=None, offline: bool = True,
                    log=print) -> PreparedSession:
    """Run the M07 backend once (no figures) and keep its context. offline=True reads the
    FastF1 cache only; offline=False is the single acquisition path for a new session (the
    M07 adapter applies the validation firewall before any request; authentication is
    FastF1's own, never handled here).

    Raises SessionNotPrepared when M07 rejects the session; per-battle limitations stay on the
    battles (BattleResult.status, reasons)."""
    from apex.comparison import run_qualifying_comparison
    out = Path(output_dir) if output_dir else DEFAULT_OUTPUT / "m07"
    res = run_qualifying_comparison(year, event, battle, offline=offline, session=session,
                                    log=log, output_dir=out, figures=False,
                                    position_screen=position_screen)
    if not res.context:
        raise SessionNotPrepared(f"{year} {event}: " + "; ".join(
            f"{r.code}: {r.message}" for r in res.reasons))
    return PreparedSession(res)
