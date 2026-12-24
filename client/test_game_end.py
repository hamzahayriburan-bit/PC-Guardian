from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import game_end
import tracker


class TestEnd(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=".")
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.enterContext(patch.multiple(tracker, DATA_DIR=self.folder, DATA_FILE=self.folder/"usage.json"))
        self.enterContext(patch("time.time", return_value=1000))
        self.games = tracker.UsageTracker(120, self.folder/"games.json")
        self.games.used_seconds = 7200
        self.wall = self.enterContext(patch("time.time", return_value=1000))
        self.clock = self.enterContext(patch("time.monotonic", return_value=1000))
        self.windows = self.enterContext(patch("game_end.game_windows",return_value={(10,1):44}))
        self.close = self.enterContext(patch("game_end.request_close",return_value=True))
        self.end = game_end.GameEnd(self.games, {"games":{"cs2.exe":"CS2","other.exe":"Other"}})

    def test_grace_and_relaunch(self):
        self.assertEqual(self.end.names, {"cs2.exe"})
        self.assertIn("05:00", self.end.tick(True,False))
        self.wall.return_value = 1299
        self.assertEqual(tracker.UsageTracker(120,self.games.path).grace(),1)
        self.end.tick(True,False)
        self.close.assert_not_called()
        self.wall.return_value = 1300
        self.end.tick(True,True)
        self.close.assert_not_called()
        self.end.tick(True,False)
        self.clock.return_value += 2
        self.end.tick(True,False)
        self.close.assert_called_once_with((10,1),44)
        self.windows.return_value = {(10,2):50}
        self.clock.return_value += 2
        self.end.tick(True,False)
        self.assertEqual(self.close.call_count,2)

    def test_panel_cancels(self):
        b = tracker.Budgets(tracker.UsageTracker(), self.games)
        self.end.tick(True,False)
        self.assertEqual(b.command("add", 15)["game"]["grace"],300)
        self.assertEqual(b.command("game_add", 15)["game"]["grace"],0)
        self.wall.return_value = 1500
        self.end.tick(True,False)
        self.close.assert_not_called()
        self.assertEqual(self.games.get_remaining(),900)
