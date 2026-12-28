import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from status import latest, report


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 28, tzinfo=timezone.utc)
        self.window = dict(used_percent=60, window_minutes=300, resets_at=self.now.timestamp()+60)
        self.limits = dict(limit_id="codex", primary=self.window, secondary=dict(self.window, window_minutes=10080))

    def status(self, age=0):
        return report((self.now-timedelta(seconds=age), self.limits), 20, self.now)["status"]

    def test_latest_valid_observation(self):
        def event(age, kind):
            data = dict(type="token_count", rate_limits=dict(self.limits, limit_id=kind))
            return json.dumps(dict(timestamp=(self.now-timedelta(seconds=age)).isoformat(), payload=data))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(latest(root))
            folder = root / "sessions"
            folder.mkdir()
            (folder/"a.jsonl").write_text(event(1,"codex")+"\n"+event(0,"other")+"\n"+'{"token_count":"rate_limits"')
            (folder/"b.jsonl").write_text(event(5,"codex"))
            data = report(latest(root), 20, self.now)
            self.assertEqual(data["observed"], (self.now-timedelta(seconds=1)).astimezone().isoformat())
            self.assertEqual(data["windows"]["secondary"]["remaining_percent"],40)
            self.assertEqual(data["status"],"above reserve")

    def test_both_windows_count(self):
        for key in ("primary", "secondary"):
            self.limits[key]["used_percent"] = 80
            self.assertEqual(self.status(), "low")
            self.limits[key]["used_percent"] = 60
        self.limits["spend_control_reached"] = True
        self.assertEqual(self.status(), "low")

    def test_missing_stale_or_reset_is_never_an_all_clear(self):
        self.assertEqual(report(None, 20, self.now)["status"], "unknown")
        self.assertEqual(self.status(901), "stale")
        self.assertEqual(self.status(-1), "stale")
        self.window["resets_at"] = self.now.timestamp()
        self.assertEqual(self.status(), "unknown")
        self.limits["primary"] = {"used_percent": "missing"}
        self.assertEqual(self.status(), "unknown")
        del self.limits["primary"]
        self.assertEqual(self.status(), "unknown")
