"""Canonical official race numbers (M07 final corrections, 28 November 2026).

Race-control messages, FIA sheets and FastF1 can print a car number with a leading zero or as a
float ("CAR 04", "4.0"). APEX keys every classification, lap and message on the official number
as F1 publishes it: "04" is car "4", "07" is car "7", "10" stays "10". Non-numeric text is
returned stripped and unchanged, never guessed. Lap numbers and driver codes are not car numbers
and never pass through this function.
"""
from __future__ import annotations

import re


_NUM = re.compile(r"^(\d+)(?:\.0+)?$")


def car_number(x) -> str:
    s = str(x).strip()
    m = _NUM.match(s)
    return str(int(m.group(1))) if m else s
