"""Driver identity colours (team colours) for M04 figures, with contrast and CVD checks.

Identity colours and measurement colour scales are separate jobs: a team colour identifies a
driver (headings, swatches, traces, markers, legends); speed, throttle, acceleration and
speed-difference maps keep their own quantitative scales.

Source of the identity colours
  TEAM_COLOURS[2026] is the ``TeamColour`` field of the Formula 1 live-timing driver list for
  the 2026 Azerbaijan Grand Prix qualifying session, read through FastF1
  ``session.results["TeamColor"]``. It is NOT FastF1's built-in plotting palette
  (``fastf1.plotting``), which differs for several 2026 teams.

Plot variants
  Some official colours are too light for thin lines on a light surface (Mercedes #00D7B6
  has a contrast of about 1.9:1). ``plot_variant`` keeps the OKLCH hue and chroma and lowers
  the lightness until the WCAG contrast against the surface is at least ``min_contrast``
  (3:1 is the WCAG 2.x minimum for graphical objects). The official colour is reported
  alongside the variant.

Pair separation
  Two drivers' plot colours are compared in OKLab (Delta E x 100) for normal vision and under
  simulated protanopia, deuteranopia and tritanopia (Machado, Oliveira and Fernandes 2009,
  severity 1). If a pair is too close (for example team-mates), role B gets a lightness-shifted
  variant and a dashed line style so that identity never depends on hue alone.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SURFACE = "#fcfcfb"

TEAM_COLOURS: dict[int, dict[str, str]] = {
    2026: {
        "Mercedes": "#00D7B6",
        "Ferrari": "#ED1131",
        "McLaren": "#F47600",
        "Red Bull Racing": "#4781D7",
        "Alpine": "#00A1E8",
        "Williams": "#1868DB",
        "Haas F1 Team": "#9C9FA2",
        "Racing Bulls": "#6C98FF",
        "Audi": "#F50537",
        "Aston Martin": "#229971",
        "Cadillac": "#909090",
    },
    2025: {                         # see COLOUR_SOURCE_2025 (added for the M06 gallery)
        "Red Bull Racing": "#3671C6",
        "McLaren": "#FF8000",
        "Ferrari": "#E80020",
        "Mercedes": "#27F4D2",
        "Racing Bulls": "#6692FF",
        "Williams": "#64C4FF",
        "Haas F1 Team": "#B6BABD",
        "Alpine": "#0093CC",
        "Aston Martin": "#229971",
        "Kick Sauber": "#52E252",
    },
}
COLOUR_SOURCE = ("Formula 1 live-timing TeamColour, 2026 Azerbaijan GP qualifying "
                 "(FastF1 session.results)")
COLOUR_SOURCE_2025 = ("Formula 1 live-timing TeamColour, 2025 Japanese GP qualifying "
                      "(FastF1 session.results)")

MIN_DE_NORMAL = 15.0   # OKLab x100: below this, full-colour readers cannot separate the pair
MIN_DE_CVD = 8.0       # OKLab x100 under each CVD simulation

_CVD = {
    "protan": np.array([[0.152286, 1.052583, -0.204868],
                        [0.114503, 0.786281, 0.099216],
                        [-0.003882, -0.048116, 1.051998]]),
    "deutan": np.array([[0.367322, 0.860646, -0.227968],
                        [0.280085, 0.672501, 0.047413],
                        [-0.011820, 0.042940, 0.968881]]),
    "tritan": np.array([[1.255528, -0.076749, -0.178779],
                        [-0.078411, 0.930809, 0.147602],
                        [0.004733, 0.691367, 0.303900]]),
}


# ------------------------------------------------------------------ colour maths
def hex_to_rgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"expected #rrggbb, got {h!r}")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=float) / 255.0


def rgb_to_hex(rgb) -> str:
    c = np.clip(np.round(np.asarray(rgb, dtype=float) * 255.0), 0, 255).astype(int)
    return "#{:02x}{:02x}{:02x}".format(*c)


def _to_linear(c):
    c = np.asarray(c, dtype=float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _to_srgb(c):
    c = np.clip(np.asarray(c, dtype=float), 0.0, 1.0)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def _lin_to_oklab(lin):
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                   [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                   [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return m2 @ np.cbrt(m1 @ lin)


def _oklab_to_lin(lab):
    m2i = np.array([[1.0, 0.3963377774, 0.2158037573],
                    [1.0, -0.1055613458, -0.0638541728],
                    [1.0, -0.0894841775, -1.2914855480]])
    m1i = np.array([[4.0767416621, -3.3077115913, 0.2309699292],
                    [-1.2684380046, 2.6097574011, -0.3413193965],
                    [-0.0041960863, -0.7034186147, 1.7076147010]])
    return m1i @ (m2i @ lab) ** 3


def oklab(h: str) -> np.ndarray:
    return _lin_to_oklab(_to_linear(hex_to_rgb(h)))


def delta_e(h1: str, h2: str, cvd: str | None = None) -> float:
    """OKLab distance x 100, optionally after simulating a colour-vision deficiency."""
    a, b = _to_linear(hex_to_rgb(h1)), _to_linear(hex_to_rgb(h2))
    if cvd is not None:
        a, b = np.clip(_CVD[cvd] @ a, 0, 1), np.clip(_CVD[cvd] @ b, 0, 1)
    return float(100.0 * np.linalg.norm(_lin_to_oklab(a) - _lin_to_oklab(b)))


def min_cvd_delta_e(h1: str, h2: str) -> float:
    return min(delta_e(h1, h2, c) for c in _CVD)


def relative_luminance(h: str) -> float:
    return float(np.array([0.2126, 0.7152, 0.0722]) @ _to_linear(hex_to_rgb(h)))


def contrast_ratio(h1: str, h2: str = SURFACE) -> float:
    la, lb = sorted((relative_luminance(h1), relative_luminance(h2)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def with_lightness(h: str, L: float) -> str:
    """Same OKLab hue and chroma direction, new lightness L (0-1), gamut-clipped by
    reducing chroma until the colour is displayable."""
    lab = oklab(h)
    for k in np.linspace(1.0, 0.0, 41):
        lin = _oklab_to_lin(np.array([L, lab[1] * k, lab[2] * k]))
        if np.all(lin >= -1e-6) and np.all(lin <= 1 + 1e-6):
            return rgb_to_hex(_to_srgb(lin))
    return rgb_to_hex(_to_srgb(_oklab_to_lin(np.array([L, 0.0, 0.0]))))


def plot_variant(h: str, surface: str = SURFACE, min_contrast: float = 3.0) -> str:
    """The official colour if it reaches min_contrast against surface, else the lightest
    same-hue darkening that does."""
    if contrast_ratio(h, surface) >= min_contrast:
        return rgb_to_hex(hex_to_rgb(h))
    L0 = oklab(h)[0]
    for L in np.arange(L0, 0.2, -0.005):
        c = with_lightness(h, L)
        if contrast_ratio(c, surface) >= min_contrast:
            return c
    raise ValueError(f"cannot reach contrast {min_contrast} for {h}")


def tint(h: str, amount: float = 0.62, surface: str = SURFACE) -> str:
    """Mix toward the surface (for secondary fills such as transition intervals)."""
    return rgb_to_hex((1 - amount) * hex_to_rgb(h) + amount * hex_to_rgb(surface))


# ------------------------------------------------------------------ identity
def team_colour(team: str, season: int) -> str:
    """Official identity colour; raises if the team or season is not registered (never
    falls back to an arbitrary colour)."""
    try:
        return TEAM_COLOURS[season][team]
    except KeyError:
        raise KeyError(f"no registered identity colour for team {team!r} in {season}; add it "
                       "to apex.corners.style.TEAM_COLOURS from an authoritative source") from None


@dataclass(frozen=True)
class PairStyle:
    official: dict          # role -> official team colour
    colour: dict            # role -> plot colour (contrast-checked)
    light: dict             # role -> tint for secondary fills
    marker: dict            # role -> marker shape (secondary identity encoding)
    linestyle: dict         # role -> line style ("-" unless the pair needs a fallback)
    de_normal: float        # OKLab x100 between the two plot colours
    de_cvd_min: float       # minimum over protan / deutan / tritan simulations
    fallback: bool          # True when role B was shifted and dashed

    def describe(self, names: dict) -> str:
        parts = [f"{names[r]} {self.official[r].upper()}"
                 + (f" (plotted {self.colour[r]})" if self.colour[r].lower()
                    != self.official[r].lower() else "") for r in ("A", "B")]
        return " · ".join(parts)


def pair_style(team_a: str, team_b: str, season: int, *, surface: str = SURFACE,
               official: dict | None = None) -> PairStyle:
    """official: optional {"A": hex, "B": hex} taken from the session's own live-timing
    TeamColour field (M07, any season). Without it the registered TEAM_COLOURS are used."""
    off = (dict(official) if official is not None else
           {"A": team_colour(team_a, season), "B": team_colour(team_b, season)})
    col = {r: plot_variant(off[r], surface) for r in off}
    ls = {"A": "-", "B": "-"}
    de, dc = delta_e(col["A"], col["B"]), min_cvd_delta_e(col["A"], col["B"])
    fallback = de < MIN_DE_NORMAL or dc < MIN_DE_CVD
    if fallback:
        La = oklab(col["A"])[0]
        Lb = La - 0.2 if La > 0.5 else La + 0.2
        col["B"] = with_lightness(col["B"], Lb)
        if contrast_ratio(col["B"], surface) < 3.0:
            col["B"] = plot_variant(col["B"], surface)
        ls["B"] = (0, (4, 1.6))
        de, dc = delta_e(col["A"], col["B"]), min_cvd_delta_e(col["A"], col["B"])
    return PairStyle(official=off, colour=col, light={r: tint(col[r]) for r in col},
                     marker={"A": "o", "B": "s"}, linestyle=ls, de_normal=de, de_cvd_min=dc,
                     fallback=fallback)
