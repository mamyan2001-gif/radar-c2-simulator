"""RCS vs aspect angle model."""

from __future__ import annotations

import math


def rcs_aspect_factor(azimuth_deg: float, heading_deg: float) -> float:
    aspect = abs((heading_deg - azimuth_deg + 180) % 360 - 180)
    return 0.35 + 0.65 * (math.cos(math.radians(aspect)) ** 2)
