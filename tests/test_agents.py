"""Tests for virtual agent planning and movement."""

from __future__ import annotations

import unittest

from backend.agents.pathfinding import astar_path
from backend.agents.virtual_agent import VirtualAgent


class VirtualAgentTests(unittest.TestCase):
    def test_astar_routes_around_obstacles(self) -> None:
        path = astar_path((0, 0), (0, 2), {(0, 1)}, rows=3, cols=3)

        self.assertEqual(path[0], (0, 0))
        self.assertEqual(path[-1], (0, 2))
        self.assertNotIn((0, 1), path)

    def test_astar_returns_no_route_when_goal_is_blocked(self) -> None:
        self.assertEqual(astar_path((0, 0), (0, 1), {(0, 1)}, rows=2, cols=2), [])

    def test_virtual_agent_stops_and_requests_replan_on_new_obstacle(self) -> None:
        agent = VirtualAgent("DR-01", "drone", (0, 0), 10)
        self.assertTrue(agent.assign("task-1", (0, 2), set()))

        update = agent.advance({agent.path[1]})

        self.assertFalse(update["moved"])
        self.assertEqual(agent.status, "replan_required")
        self.assertEqual(agent.position, (0, 0))


if __name__ == "__main__":
    unittest.main()
