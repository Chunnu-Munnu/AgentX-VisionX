"""Smoke tests for the demo UI backend:  python -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import serve_ui  # noqa: E402


class UITests(unittest.TestCase):
    def test_correction_preset_commits_on_green(self):
        p = next(x for x in serve_ui.presets() if x["id"] == "dev-0191")
        r = serve_ui.run(p["text"], 0.02)
        self.assertEqual(r["final"], p["target"])
        at = [s["i"] for s in r["steps"] if s["commit"]]
        self.assertEqual(r["steps"][at[0] - 1]["word"], "green")
        self.assertTrue(any(s.get("gate") and s["gate"]["ev"] < 0 for s in r["steps"]))
        self.assertEqual(r["searches"], 1)

    def test_metrics_read(self):
        rows = serve_ui.metrics()
        self.assertEqual(rows[0]["score"], 47.7)


if __name__ == "__main__":
    unittest.main()
