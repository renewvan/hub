"""Tests for bin/clear_old_topics.py: which retained topics are from the layout before ADR 0039.
The broker side is not exercised here; everything broker-shaped is a plain {topic: payload} dict."""

import unittest
from pathlib import Path

import clear_old_topics

OLD = [
    "renewvan/demo/battery/house/soc",
    "renewvan/demo/venus/info",
    "renewvan/kiosk/display/power",
    "renewvan/router/x/raw",
    "renewvan/tailscale/status",
    "renewvan/tank/fresh/level",
    "renewvan/venus/info",
]
NEW = [
    "renewvan/entity/tank/fresh/level",
    "renewvan/driver/venus/info",
    "renewvan/driver/router/raw/x",
    "renewvan/hub/fleet",
    "renewvan/hub/kiosk/display/power",
    "renewvan/demo/enabled",
    "renewvan/demo/health",
    "renewvan/demo/entity/battery/house/soc",
    "renewvan/demo/driver/venus/info",
]


class OldTopicsTest(unittest.TestCase):
    def test_lists_exactly_the_old_layout_topics_sorted(self):
        retained = {t: "x" for t in NEW + OLD}
        self.assertEqual(clear_old_topics.old_topics(retained), OLD)

    def test_nothing_old_on_a_new_layout_bus(self):
        self.assertEqual(clear_old_topics.old_topics({t: "x" for t in NEW}), [])

    def test_short_topics_do_not_crash_and_are_old(self):
        retained = {"renewvan": "x", "renewvan/demo": "x"}
        self.assertEqual(clear_old_topics.old_topics(retained), ["renewvan", "renewvan/demo"])


class DeployShipsTheToolTest(unittest.TestCase):
    def test_deploy_ships_the_tool_to_the_pi(self):
        deploy = (Path(__file__).resolve().parent / "deploy.sh").read_text()
        self.assertRegex(deploy, r"rsync -az [^\n]*bin/clear_old_topics\.py [^\n]*/bin/")


if __name__ == "__main__":
    unittest.main()
