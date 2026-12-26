import unittest
from unittest.mock import patch, Mock
import admin_start
import windows
import panel


class TestPanelStartup(unittest.TestCase):
    def test_personal_login(self):
        code = "a"*32
        with patch("winreg.CreateKeyEx"), patch("winreg.SetValueEx") as reg, patch("win32cred.CredWrite") as cred:
            admin_start.enable(code, "sınama-şifresi")
            self.assertIsInstance(cred.call_args.args[0]["CredentialBlob"], str)
            self.assertNotEqual(reg.call_args.args[1], windows.NAME)
            self.assertIn("--auto-panel",reg.call_args.args[-1])
            self.assertNotIn("sınama",reg.call_args.args[-1])
            with patch("admin_start.enabled",return_value=True), patch("win32cred.CredRead",return_value=cred.call_args.args[0]):
                self.assertIsNone(admin_start.restore({}))
                self.assertEqual(admin_start.restore({code:"192.168.1.3"}),("192.168.1.3",code,"sınama-şifresi"))

    def test_disable(self):
        with patch("winreg.CreateKeyEx"), patch("winreg.DeleteValue") as reg, patch("win32cred.CredDelete") as cred:
            admin_start.disable()
            self.assertEqual(reg.call_args.args[1],"PCGuardianAdmin")
            cred.assert_called_once()

    def test_minimize(self):
        app = Mock()
        app.monitor.window = None
        panel.Admin.minimize(app)
        app.tray.minimize.assert_called_once()
        app.monitor.close.assert_not_called()
        app.root.destroy.assert_not_called()
