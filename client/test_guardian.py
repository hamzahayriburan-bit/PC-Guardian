import unittest
from datetime import date
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch, Mock
import main
import tracker
import activity


class Tests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        self.enterContext(patch.multiple(tracker, DATA_DIR=folder, DATA_FILE=folder/"usage.json"))
        self.clock = self.enterContext(patch("tracker.time.monotonic", return_value=0))
        self.t = tracker.UsageTracker()
        self.t.resume()

    def tick(self, active=True, seconds=1):
        self.clock.return_value += seconds
        self.t.set_counting(active)

    def test_limit(self):
        self.assertEqual(self.t.get_remaining(), 10800)
        self.t.used_seconds = 10798.9
        self.tick()
        self.assertEqual(self.t.get_remaining(), 1)
        self.tick()
        self.assertTrue(self.t.is_expired())

    def test_idle_resume(self):
        for idle in [300, 310, 0, 1]:
            with patch("activity.get_idle_seconds", return_value=idle):
                self.tick(activity.is_user_active())
        self.assertEqual(self.t.get_used(), 2)

    def test_games(self):
        for exe in ["CS2.EXE", "re3.exe", "ROBLOXPLAYERBETA.EXE", "Windows10Universal.exe"]:
            with patch("activity.process_names", side_effect=OSError), patch("psutil.process_iter", return_value=[Mock(info={"name": exe})]):
                self.assertEqual(activity.running_game(main.load_config()["games"]),
                                 {k.lower(): v for k, v in main.load_config()["games"].items()}[exe.lower()])

    def test_reload(self):
        self.tick(seconds=2.5)
        self.assertEqual(tracker.UsageTracker().used_seconds, 2.5)

    def test_midnight(self):
        self.t.used_seconds = 10800
        self.t.today = "2000-01-01"
        self.tick()
        self.assertEqual(self.t.get_used(), 0)
        self.tick()
        self.assertEqual(self.t.get_used(), 1)

    def test_failed_replace(self):
        self.tick()
        with patch.object(Path, "replace", side_effect=OSError), self.assertRaises(OSError):
            self.tick()
        self.assertEqual(tracker.UsageTracker().get_used(), 1)

    def test_window(self):
        game = self.enterContext(patch("main.running_game", return_value=None))
        active = self.enterContext(patch("main.is_user_active", return_value=True))
        alert = self.enterContext(patch("main.messagebox.showwarning"))
        lock = self.enterContext(patch("windows.lock", return_value=True))
        locked = self.enterContext(patch("windows.locked", return_value=False))
        mouse = self.enterContext(patch("activity.MouseActivity.recent", return_value=False))
        app = main.PCGuardian()
        def cleanup():
            for timer in app.root.tk.call("after", "info"):
                app.root.after_cancel(timer)
            app.root.destroy()
        self.addCleanup(cleanup)
        app.root.attributes("-alpha", 0)
        app.root.update()
        self.assertEqual(app.ui.timer_label.cget("text"), "03:00:00")
        app.ui.start = -1
        app.ui.animate()
        self.assertGreater(len(app.ui.canvas.find_all()), 60)
        self.assertGreater(len(app.ui.games.canvas.find_all()), 60)
        self.assertEqual(app.ui.game_left.cget("text"), "02:00:00")
        for name, expected in [("Roblox",1), ("Roblox",1), (None,1), (None,2)]:
            game.return_value = name
            self.clock.return_value += 1
            app.update()
            self.assertEqual(app.tracker.get_used(), expected)
            if name and self.clock.return_value == 2:
                self.assertEqual(app.ui.game_name.cget("text"), "Roblox")
                self.assertIn("Oyun modu", app.ui.badge.cget("text"))
                self.assertIn("00:00:01", app.ui.session.cget("text"))
            if not name:
                self.assertEqual(app.ui.game_name.cget("text"), "Oyun açık değil")
        self.assertEqual(app.games.get_used(),2)
        self.assertIn("01:59:58",app.ui.game_left.cget("text"))
        active.return_value = False
        app.update()
        self.assertIn("Boşta", app.ui.status_label.cget("text"))
        for remaining in [900, 899, 300, 299]:
            app.tracker.used_seconds = 10800 - remaining
            app.update()
        self.assertEqual(alert.call_count, 2)
        mouse.return_value = True
        app.update()
        self.clock.return_value += 2
        app.update()
        self.assertEqual(app.tracker.get_remaining(), 297)
        app.tracker.used_seconds = 10800
        app.update()
        app.update()
        lock.assert_called_once()
        locked.return_value = True
        app.tracker.command("add", 20)
        app.update()
        self.clock.return_value += 3
        app.update()
        self.assertEqual(app.tracker.get_remaining(), 1200)
        locked.return_value = False
        app.update()
        self.clock.return_value += 2
        app.update()
        self.assertEqual(app.tracker.get_remaining(), 1198)
        app.tracker.used_seconds = 12000
        app.update()
        self.assertEqual(lock.call_count, 2)



    def test_library(self):
        process = Mock(pid=42, info={"name": "sample.exe"})
        with patch("activity.process_names", side_effect=OSError), patch("psutil.process_iter", return_value=[process]), patch("activity.window_pids", return_value={42}):
            for path, expected in [
                ("D:/Steam/steamapps/common/New Game/bin/sample.exe", "New Game"),
                ("C:/XboxGames/Racing/Content/sample.exe", "Racing"),
                ("D:/Steam/steamapps/common/New Game/Launcher.exe", None),
                ("C:/Roblox/RobloxStudioBeta.exe", None),
                ("C:/Apps/browser.exe", None),
            ]:
                process.exe.return_value = path
                self.assertEqual(activity.running_game({}), expected)

    def test_native_names(self):
        with patch("activity.process_names", return_value={42:"ROBLOXPLAYERBETA.EXE"}):
            self.assertEqual(activity.running_game({"RobloxPlayerBeta.exe":"Roblox"}), "Roblox")

    def test_native_library(self):
        with patch("activity.process_names", return_value={42:"game.exe"}), patch("activity.window_pids",return_value={42}), patch("psutil.Process") as proc:
            proc.return_value.exe.return_value = "D:/Steam/steamapps/common/Sample/game.exe"
            self.assertEqual(activity.running_game({}), "Sample")

    def test_real_process(self):
        import psutil
        self.assertEqual(activity.running_game({psutil.Process().name(): "Test"}), "Test")



    def test_cursor(self):
        cursor = activity.MouseActivity()
        def move(ptr):
            ptr._obj.x = int(self.clock.return_value)
            return True
        with patch.object(activity.ctypes.windll.user32, "GetCursorPos", side_effect=move):
            self.assertFalse(cursor.recent(300))
            self.clock.return_value = 301
            self.assertTrue(cursor.recent(300))
            self.clock.return_value = 400
            with patch.object(activity.ctypes.windll.user32, "GetCursorPos", return_value=False):
                self.assertTrue(cursor.recent(300))
                self.clock.return_value = 601
                self.assertFalse(cursor.recent(300))

    def test_startup(self):
        import windows
        with patch("winreg.CreateKeyEx") as key, patch("winreg.SetValueEx") as write, patch("winreg.DeleteValue") as delete:
            windows.set_startup(True)
            self.assertEqual(write.call_args.args[-1], windows.startup_command())
            windows.set_startup(False)
            delete.assert_called_once_with(key.return_value.__enter__.return_value, "PCGuardian")
