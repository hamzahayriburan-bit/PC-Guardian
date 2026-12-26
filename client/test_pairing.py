import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import time
import discovery
import tracker
import remote
import panel


class Pairing(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.enterContext(patch.multiple(tracker, DATA_DIR=self.folder, DATA_FILE=self.folder/"usage.json"))
        self.t = tracker.UsageTracker()

    def test_discovery(self):
        code = "b"*32
        beacon = discovery.Beacon(code, ("127.0.0.1", 0))
        self.addCleanup(beacon.close)
        found = discovery.find(beacon.sock.getsockname(), .2)
        self.assertEqual(found, {code:"127.0.0.1"})
        discovery.save(self.folder, found)
        self.assertEqual(discovery.load(self.folder), found)

    def test_request(self):
        self.t.ask(45)
        self.assertEqual(tracker.UsageTracker().command("status")["requested"],45)
        self.t.today = "2000-01-01"
        self.t.update()
        self.assertEqual(self.t.requested,0)
        self.t.ask(15)
        self.t.ask(0)
        self.assertEqual(self.t.requested,0)

    def test_panel(self):
        beep = self.enterContext(patch('winsound.MessageBeep'))
        password = "only-a-local-test"
        remote.setup(self.folder,password)
        games = tracker.UsageTracker(120, self.folder/"games.json")
        games.ask(15)
        results = []
        server = remote.Server(self.folder,tracker.Budgets(self.t, games, lambda *args: results.append(args)).command,("127.0.0.1",0))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        code = server.auth["code"]
        self.enterContext(patch("discovery.find",return_value={code:"127.0.0.1"}))
        confirm = self.enterContext(patch("panel.messagebox.askyesno",return_value=True))
        original = remote.request
        self.enterContext(patch("remote.request",side_effect=lambda *args,**kwargs:original(*args,port=server.server_address[1],**kwargs)))
        self.t.ask(30,"Ödevimi bitireceğim.")
        a = panel.Admin()
        a.root.withdraw()
        def cleanup():
            for timer in a.root.tk.call("after","info"):
                a.root.after_cancel(timer)
            a.root.destroy()
        self.addCleanup(cleanup)
        def wait():
            end = time.monotonic()+5
            while a.busy and time.monotonic()<end:
                a.root.update()
                time.sleep(.02)
            self.assertFalse(a.busy)
        a.populate({code:"127.0.0.1"})
        a.password.insert(0,password)
        a.call("status")
        wait()
        self.assertEqual(a.requested,30)
        a.root.update()
        self.assertTrue(a.requests.window.winfo_ismapped())
        self.assertEqual(a.root.state(),"withdrawn")
        self.assertEqual(len(a.requests.buttons),4)
        a.requests.sync(a.snapshot)
        beep.assert_called_once()
        self.assertEqual(a.requests.active[self.t.request_id][2],"Ödevimi bitireceğim.")
        a.requests.fields[self.t.request_id].insert(0,"Tamam, kolay gelsin!")
        a.requests.fields[games.request_id].insert(0,"Son maç.")
        a.requests.buttons[self.t.request_id, "approve"].invoke()
        wait()
        self.assertEqual(results[-1],(False,True,30,"Tamam, kolay gelsin!"))
        self.assertEqual(a.requests.fields[games.request_id].get(),"Son maç.")
        self.assertEqual(a.timer.cget("text"),"03:30:00")
        self.assertEqual(a.requested,0)
        a.login()
        a.password.insert(0,password)
        a.call("status")
        wait()
        confirm.assert_called_once()
        self.assertNotIn(password,(self.folder/"paired.json").read_text())
        for n in [15,30,60]:
            a.call("add",n)
            wait()
        self.assertEqual(self.t.bonus,135)
        a.mode.set("Oyun")
        a.switch("Oyun")
        self.assertEqual(a.timer.cget("text"), "02:00:00")
        self.assertEqual(a.requested, 15)
        a.ask.invoke()
        wait()
        a.call("limit", 90)
        wait()
        a.call("add", 30)
        wait()
        self.assertEqual(a.timer.cget("text"), "02:15:00")
        self.assertEqual(self.t.base, 180)
        self.assertEqual(self.t.bonus,135)
        self.assertEqual(games.bonus,45)
        self.t.ask(10)
        a.call("status")
        wait()
        a.requests.later()
        a.requests.reopen(self.t.request_id)
        a.requests.fields[self.t.request_id].insert(0,"Yarın erken kalkacaksın.")
        a.requests.buttons[self.t.request_id,"reject"].invoke()
        wait()
        self.assertEqual(results[-1],(False,False,10,"Yarın erken kalkacaksın."))
        self.assertEqual(self.t.requested,0)
        self.assertEqual(self.t.bonus,135)
        self.assertIsNone(a.requests.window)
        games.ask(22)
        a.call("status")
        wait()
        a.requests.later()
        a.requests.sync(a.snapshot)
        self.assertIsNone(a.requests.window)
        a.reject.invoke()
        wait()
        self.assertEqual(games.requested,0)
        self.assertEqual(games.bonus,45)
        a.minutes.insert(0,"10")
        a.subtract.invoke()
        wait()
        self.assertEqual(games.deducted,600)
        self.assertEqual(self.t.deducted,0)
        a.mode.set("Normal kullanım")
        a.switch("Normal kullanım")
        a.minutes.insert(0,"20")
        a.subtract.invoke()
        wait()
        self.assertEqual(self.t.deducted,1200)
        self.assertEqual(self.t.get_used(),0)
        a.monitor.show()
        a.root.update()
        self.assertTrue(a.monitor.days)
        wait()
        with patch("remote.request",side_effect=OSError), patch.object(a.monitor,"alert") as alert:
            a.call("status")
            wait()
            self.assertIn("Çevrimdışı",a.connection.cget("text"))
            a.monitor.lost()
            alert.assert_called_once()
        a.call("status")
        wait()
        self.assertIn("geri geldi",a.monitor.events[0])
        a.login()

    def test_dual_reset(self):
        path = self.folder/"games.json"
        games = tracker.UsageTracker(120, path)
        budgets = tracker.Budgets(self.t, games)
        budgets.command("limit", 200)
        budgets.command("game_limit", 100)
        budgets.command("add", 10)
        budgets.command("game_add", 25)
        self.assertEqual(tracker.UsageTracker(120,path).get_remaining(), 7500)
        self.assertEqual(tracker.UsageTracker().get_remaining(), 12600)
        for t in (games,self.t):
            t.today = "2000-01-01"
            t.update()
        self.assertEqual(games.get_remaining(),6000)
        self.assertEqual(self.t.get_remaining(),12000)

    def test_stale_decisions(self):
        games = tracker.UsageTracker(120,self.folder/"games.json")
        b = tracker.Budgets(self.t,games)
        games.ask(15)
        ident = games.request_id
        self.assertEqual(tracker.UsageTracker(120,games.path).request_id, ident)
        games.ask(15)
        self.assertTrue(b.command("game_approve:"+ident,15)["stale"])
        ident = games.request_id
        self.assertTrue(b.command("game_reject:"+ident,30)["stale"])
        self.assertEqual(games.requested,15)
        b.command("game_approve:"+ident,15)
        self.assertTrue(b.command("game_approve:"+ident,15)["stale"])
        self.assertEqual(games.bonus,15)
        self.assertEqual(self.t.bonus,0)
