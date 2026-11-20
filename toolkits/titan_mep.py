# Copyright 2026 Gold Diamond Studios / PLE Titan Team
"""Mechanical & MEP 3D Orthogonal Routing Toolkit with Continuous Collision Detection."""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass
from typing import Iterator


@dataclass(frozen=True)
class Point3D:
    x: float
    y: float
    z: float

    def distance_to(self, other: Point3D) -> float:
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2 + (self.z - other.z) ** 2)

    def manhattan_to(self, other: Point3D) -> float:
        return abs(self.x - other.x) + abs(self.y - other.y) + abs(self.z - other.z)


@dataclass
class BoundingBox3D:
    min_x: float
    min_y: float
    min_z: float
    max_x: float
    max_y: float
    max_z: float

    def contains_point(self, pt: Point3D, margin: float = 0.0) -> bool:
        return (
            (self.min_x - margin) <= pt.x <= (self.max_x + margin)
            and (self.min_y - margin) <= pt.y <= (self.max_y + margin)
            and (self.min_z - margin) <= pt.z <= (self.max_z + margin)
        )

    def intersects_segment(self, p1: Point3D, p2: Point3D, margin: float = 0.0, step_m: float = 0.05) -> bool:
        """Continuous collision check along segment from p1 to p2.

        Prevents tunneling through thin partitions/walls between grid points.
        """
        dist = p1.distance_to(p2)
        if dist == 0.0:
            return self.contains_point(p1, margin)

        steps = max(2, int(math.ceil(dist / step_m)))
        for i in range(steps + 1):
            t = i / float(steps)
            curr = Point3D(
                x=p1.x + t * (p2.x - p1.x),
                y=p1.y + t * (p2.y - p1.y),
                z=p1.z + t * (p2.z - p1.z),
            )
            if self.contains_point(curr, margin):
                return True
        return False


class Orthogonal3DRouter:
    """3D A* router for clash-free duct, pipe, and cable tray routing."""

    def __init__(
        self,
        grid_step: float = 0.25,  # 250 mm discrete routing grid
        pipe_outer_radius: float = 0.10,  # 100 mm outer radius
        insulation_thickness: float = 0.05,  # 50 mm insulation
        clearance_margin: float = 0.05,  # 50 mm clearance
    ):
        self.grid_step = grid_step
        self.total_envelope_radius = pipe_outer_radius + insulation_thickness + clearance_margin
        self.obstacles: list[BoundingBox3D] = []

    def add_obstacle(self, bbox: BoundingBox3D):
        self.obstacles.append(bbox)

    def is_segment_clash_free(self, p1: Point3D, p2: Point3D) -> bool:
        """Verifies if the swept sphere/cylinder segment clashes with any obstacle."""
        for obs in self.obstacles:
            if obs.intersects_segment(p1, p2, margin=self.total_envelope_radius):
                return False
        return True

    def _round_to_grid(self, val: float) -> float:
        return round(val / self.grid_step) * self.grid_step

    def _neighbors(self, pt: Point3D) -> Iterator[Point3D]:
        s = self.grid_step
        deltas = [
            (s, 0.0, 0.0), (-s, 0.0, 0.0),
            (0.0, s, 0.0), (0.0, -s, 0.0),
            (0.0, 0.0, s), (0.0, 0.0, -s),
        ]
        for dx, dy, dz in deltas:
            yield Point3D(
                x=round(pt.x + dx, 4),
                y=round(pt.y + dy, 4),
                z=round(pt.z + dz, 4),
            )

    def route(self, start: Point3D, goal: Point3D, max_nodes: int = 25000) -> list[Point3D] | None:
        """Computes orthogonal clash-free path from start to goal via A*."""
        start_grid = Point3D(self._round_to_grid(start.x), self._round_to_grid(start.y), self._round_to_grid(start.z))
        goal_grid = Point3D(self._round_to_grid(goal.x), self._round_to_grid(goal.y), self._round_to_grid(goal.z))

        # Priority queue: (f_score, g_score, count, Point3D)
        counter = 0
        open_set: list[tuple[float, float, int, Point3D]] = []
        heapq.heappush(open_set, (start_grid.manhattan_to(goal_grid), 0.0, counter, start_grid))

        came_from: dict[Point3D, Point3D] = {}
        g_scores: dict[Point3D, float] = {start_grid: 0.0}
        visited_count = 0

        while open_set:
            _, current_g, _, current = heapq.heappop(open_set)
            visited_count += 1

            if current == goal_grid or current.distance_to(goal_grid) < (self.grid_step / 2.0):
                # Reconstruct path
                path = [current]
                while current in came_from:
                    current = came_from[current]
                    path.append(current)
                path.reverse()
                return path

            if visited_count > max_nodes:
                return None

            for nxt in self._neighbors(current):
                if not self.is_segment_clash_free(current, nxt):
                    continue

                tentative_g = current_g + self.grid_step
                if nxt not in g_scores or tentative_g < g_scores[nxt]:
                    came_from[nxt] = current
                    g_scores[nxt] = tentative_g
                    f_score = tentative_g + nxt.manhattan_to(goal_grid)
                    counter += 1
                    heapq.heappush(open_set, (f_score, tentative_g, counter, nxt))

        return None
