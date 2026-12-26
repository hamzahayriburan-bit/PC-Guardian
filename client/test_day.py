import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import tracker


class DayChange(TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.enterContext(patch.multiple(tracker,DATA_DIR=root,DATA_FILE=root/"usage.json"))
        calendar = self.enterContext(patch("tracker.date", wraps=date))
        self.today = calendar.today
        self.today.return_value = date(2026,12,31)
        self.normal = tracker.UsageTracker()
        self.games = tracker.UsageTracker(120, root/"games.json")
        self.b = tracker.Budgets(self.normal,self.games)

    def test_midnight_without_input(self):
        self.normal.used_seconds = 10800
        self.games.command("subtract",30)
        self.normal.ask(15,"test")
        self.today.return_value = date(2027,1,1)
        status = self.b.command("status")
        self.assertEqual(status["remaining"],10800)
        self.assertEqual(status["game"]["remaining"],7200)
        self.assertEqual(status["requested"],0)
        self.assertEqual(status["history"][1][1],10800)

    def test_restart_new_day(self):
        self.normal.command("limit",150)
        self.normal.command("add",15)
        self.normal.used_seconds = 1800
        self.normal.command("subtract",10)
        self.today.return_value = date(2027,1,2)
        loaded = tracker.UsageTracker()
        self.assertEqual(loaded.get_remaining(),9000)
        data = json.loads(loaded.path.read_text())
        self.assertEqual(data["date"],"2027-01-02")
        self.assertEqual(data["history"]["2026-12-31"],1800)
        self.assertEqual((data["used_seconds"],data["bonus"],data["deducted"]),(0,0,0))

    def test_clamp_restore_and_isolation(self):
        self.normal.used_seconds = 10712
        response = self.b.command("subtract:2026-12-31",60)
        self.assertEqual(response["removed"],88)
        self.assertEqual(response["remaining"],0)
        self.assertEqual(tracker.UsageTracker().get_remaining(),0)
        self.assertEqual(self.b.command("add",5)["remaining"],300)
        self.assertEqual(self.games.get_remaining(),7200)
        self.assertEqual(self.normal.get_used(),10712)

    def test_stale(self):
        self.today.return_value = date(2027,1,1)
        self.assertTrue(self.b.command("subtract:2026-12-31",10)["day_changed"])
        self.assertEqual(self.normal.get_remaining(),10800)

    def test_dial_transition(self):
        import interface
        from unittest.mock import Mock
        dial = interface.Dial.__new__(interface.Dial)
        dial.canvas = Mock()
        dial.canvas.winfo_height.return_value = 300
        dial.canvas.winfo_width.return_value = 340
        dial.bg, dial.accent = interface.PANEL, interface.MINT
        dial.card, dial.percent, dial.caption = Mock(), Mock(), Mock()
        dial.origin = dial.target = dial.value = 0
        dial.last = None
        dial.set(.8, True)
        dial.draw(.25)
        self.assertTrue(0 < dial.value < .8)
        dial.draw(.95)
        self.assertAlmostEqual(dial.value, .8)
        dial.set(.2, False)
        with patch("time.monotonic", return_value=dial.since+.5):
            dial.draw(3)
        self.assertAlmostEqual(dial.value, .2)
