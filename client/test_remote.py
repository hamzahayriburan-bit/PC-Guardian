import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import remote
import tracker


class RemoteTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name)
        self.enterContext(patch.multiple(tracker, DATA_DIR=folder, DATA_FILE=folder/"usage.json"))
        self.t = tracker.UsageTracker()

    def test_authenticated(self):
        pw = "test-only-12345"
        remote.setup(tracker.DATA_DIR, pw)
        server = remote.Server(tracker.DATA_DIR, self.t.command, ("127.0.0.1", 0))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        def ask(action, minutes, password=pw, code=server.auth["code"]):
            return remote.request("127.0.0.1", code, password, action, minutes, server.server_address[1])
        self.assertEqual(ask("limit", 120)["base"], 120)
        self.assertEqual(ask("add", 25)["remaining"], 145*60)
        self.assertEqual(ask("status", 0)["bonus"], 25)
        with self.assertRaises(ValueError):
            ask("add", 4, code="wrong")
        with self.assertRaises(ValueError):
            ask("add", 4, password="wrong")
        self.assertEqual(tracker.UsageTracker().daily_limit, 145*60)

    def test_midnight_bonus(self):
        self.t.command("limit", 90)
        self.t.command("add", 30)
        self.t.today = "2001-01-01"
        self.t.resume()
        self.assertEqual(self.t.get_remaining(), 5400)
        self.assertEqual(tracker.UsageTracker().bonus, 0)

    def test_game_bonus(self):
        self.t.used_seconds = 10800
        self.t.command("add", 15)
        self.t.pause()
        self.t.last_tick -= 3
        self.t.pause()
        self.assertEqual(self.t.get_remaining(), 900)
        self.t.resume()
        self.t.last_tick -= 2
        self.t.update()
        self.assertEqual(self.t.get_remaining(), 898)

    def test_invalid(self):
        for invalid in [False, -10, 0, 1441, 1.5]:
            with self.assertRaises(ValueError):
                self.t.command("add", invalid)

    def test_decisions(self):
        games = tracker.UsageTracker(120, tracker.DATA_DIR/"games.json")
        results = []
        b = tracker.Budgets(self.t, games, lambda *args: results.append(args))
        self.t.ask(15)
        accept = "approve:" + self.t.request_id
        b.command(accept,15)
        b.command(accept,15)
        games.ask(25)
        b.command("game_reject:"+games.request_id,25)
        games.ask(45)
        b.command("game_add",20)
        b.command("game_add",5)
        b.command("status")
        self.assertEqual(results,[(False,True,15,""),(True,False,25,""),(True,True,20)])

    def test_decision_failure(self):
        games = tracker.UsageTracker(120, tracker.DATA_DIR/"games.json")
        results = []
        b = tracker.Budgets(self.t, games, lambda *args: results.append(args))
        games.ask(15)
        with patch.object(games, "save", side_effect=OSError), self.assertRaises(OSError):
            b.command("game_approve:"+games.request_id,15)
        self.assertEqual(results,[])
        self.assertEqual(games.requested,15)

    @patch("winsound.MessageBeep")
    def test_window_bridge(self, beep):
        import main
        import threading
        from concurrent.futures import ThreadPoolExecutor
        with patch("main.running_game", return_value="Fortnite"):
            app = main.PCGuardian()
            app.root.withdraw()
            try:
                remote.setup(tracker.DATA_DIR, "only-for-test")
                app.server = remote.Server(tracker.DATA_DIR, app.bridge.submit, ("127.0.0.1", 0))
                app.ask_time()
                app.root.update()
                widgets = app.request_form.winfo_children()
                by_type = {type(w).__name__:w for w in widgets}
                by_type["CTkTextbox"].insert("1.0","Maç bitmedi.")
                send = next(w for w in widgets if type(w).__name__=="CTkButton" and w.cget("text")=="Talebi gönder")
                send.invoke()
                self.assertEqual(app.games.reason, "Maç bitmedi.")
                app.games.ask(0)
                app.tracker.ask(30)
                with ThreadPoolExecutor(1) as pool:
                    future = pool.submit(remote.request, "127.0.0.1", app.server.auth["code"],
                                         "only-for-test", "approve:"+app.tracker.request_id, 30, app.server.server_address[1], "Ödevini bitir.")
                    def poll():
                        if future.done():
                            app.root.quit()
                        else:
                            app.root.after(50, poll)
                    app.root.after(50, poll)
                    app.root.after(8000, app.root.quit)
                    app.run()
                    self.assertEqual(future.result()["remaining"], 12600)
                    self.assertEqual(app.ui.timer_label.cget("text"), "03:30:00")
                    self.assertFalse(app.tracker.counting)
                    notices = app.decisions
                    app.root.update()
                    self.assertTrue(notices.window.winfo_ismapped())
                    self.assertEqual(notices.message.get("1.0","end-1c"),"Ödevini bitir.")
                    self.assertIn("30 dakika",notices.current[2])
                    self.assertEqual(notices.current[0],"Normal kullanım")
                    beep.assert_called_once()
                    notices.dismiss()
                    app.games.ask(15)
                    app.budgets.command("game_reject:"+app.games.request_id,15,"Bugünlük yeter.")
                    notices.update(True)
                    self.assertIsNone(notices.window)
                    notices.update(False)
                    self.assertEqual(notices.current[0],"Oyun")
                    self.assertIn("reddedildi",notices.current[1])
                    self.assertEqual(notices.message.get("1.0","end-1c"),"Bugünlük yeter.")
                    notices.dismiss()
            finally:
                app.close()

    def test_message_limit(self):
        self.t.ask(20, "ş"*160)
        self.assertEqual(tracker.UsageTracker().reason, "ş"*160)
        with self.assertRaises(ValueError):
            self.t.ask(15,"ğ"*161)
        b = tracker.Budgets(self.t, tracker.UsageTracker(120,tracker.DATA_DIR/"games.json"))
        with self.assertRaises(ValueError):
            b.command("approve:"+self.t.request_id,20,"ü"*161)
        self.assertEqual(self.t.requested,20)
        self.t.ask(0)
        self.assertEqual(tracker.UsageTracker().reason,"")
