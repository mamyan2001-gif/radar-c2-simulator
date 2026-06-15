"""Matplotlib airspace visualization dashboard."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional

import matplotlib.pyplot as plt

from radar_c2.protocol.packet_v2 import RadarPacketV2
from radar_c2.scenario.aircraft import Aircraft
from radar_c2.tracking.ground_truth import GroundTruthTrack


@dataclass
class RadarDashboard:
    max_range_m: float = 50_000.0
    fig: Optional[plt.Figure] = None
    ax: Optional[plt.Axes] = None

    def __post_init__(self) -> None:
        self._truth_scatter = None
        self._track_scatter = None
        self._anim = None

    def setup(self) -> None:
        self.fig, self.ax = plt.subplots(figsize=(8, 8), subplot_kw={"projection": "polar"})
        assert self.ax is not None
        self.ax.set_ylim(0, self.max_range_m)
        self.ax.set_title("Radar C2 Airspace")
        self._truth_scatter = self.ax.scatter([], [], c="lime", s=20, label="Ground Truth", alpha=0.7)
        self._track_scatter = self.ax.scatter([], [], c="red", s=40, marker="x", label="FPGA Tracks")
        self.ax.legend(loc="upper right")

    def update_frame(
        self,
        truth: Dict[int, GroundTruthTrack] | List[Aircraft],
        tracks: List[RadarPacketV2],
    ) -> None:
        if self.ax is None:
            self.setup()

        truth_theta, truth_r = [], []
        if truth:
            if isinstance(next(iter(truth.values()) if isinstance(truth, dict) else truth[0]), GroundTruthTrack):
                items = truth.values() if isinstance(truth, dict) else truth  # type: ignore[union-attr]
                for t in items:
                    truth_theta.append(math.radians(t.azimuth_deg))  # type: ignore[attr-defined]
                    truth_r.append(t.range_m)  # type: ignore[attr-defined]
            else:
                for ac in truth:  # type: ignore[union-attr]
                    truth_theta.append(math.radians(ac.azimuth_deg))
                    truth_r.append(ac.range_m)

        track_theta, track_r = [], []
        for pkt in tracks:
            track_theta.append(math.radians(pkt.azimuth_deg))
            track_r.append(pkt.range_m)

        assert self._truth_scatter is not None and self._track_scatter is not None
        self._truth_scatter.set_offsets(
            [[t, r] for t, r in zip(truth_theta, truth_r)] if truth_theta else [[0, 0]]
        )
        self._track_scatter.set_offsets(
            [[t, r] for t, r in zip(track_theta, track_r)] if track_theta else [[0, 0]]
        )

    def show(self) -> None:
        if self.fig:
            plt.show()

    def save_frame(self, path: str) -> None:
        if self.fig:
            self.fig.savefig(path, dpi=120)
