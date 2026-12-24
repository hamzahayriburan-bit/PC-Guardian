import time
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import tracker
import remote
import monitor
import tray


class Monitoring(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.enterContext(patch.multiple(tracker, DATA_DIR=self.folder, DATA_FILE=self.folder/"usage.json"))

    def test_auth(self):
        remote.setup(self.folder, "only-for-test")
        with patch("tray.simpledialog.askstring",side_effect=["wrong","only-for-test",None]), patch("tray.messagebox.showerror"):
            self.assertFalse(tray.authorize(None))
            self.assertTrue(tray.authorize(None))
            self.assertFalse(tray.authorize(None))

    def test_rollover(self):
        normal = tracker.UsageTracker()
        games = tracker.UsageTracker(120, self.folder/"games.json")
        for t, used in [(normal, 123), (games, 456)]:
            t.today = "2001-01-01"
            t.used_seconds = used
            t.save()
        games.update()
        b = tracker.Budgets(tracker.UsageTracker(), games)
        self.assertEqual(b.command("status")["history"][1], ["2001-01-01",123,456])

    def test_recovery(self):
        code = "a"*32
        m = monitor.Monitor(None,code,"127.0.0.1")
        data = dict(remaining=100,game=dict(remaining=30))
        with patch.object(m,"alert") as alert:
            for _ in range(2):
                m.received(m.host,data)
                m.lost()
                m.lost()
            self.assertEqual(alert.call_count,2)
        self.assertEqual(len(monitor.Monitor(None,code,m.host).events),3)
