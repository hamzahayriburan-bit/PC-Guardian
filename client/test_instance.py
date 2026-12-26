import unittest
import uuid
import win32event
from main import instance


class SingleInstance(unittest.TestCase):
    def test_duplicate_and_relaunch(self):
        name = "Local\\PCGuardian.Test." + uuid.uuid4().hex
        with instance(name) as first:
            with instance(name) as second:
                self.assertIsNone(second)
            self.assertEqual(win32event.WaitForSingleObject(first, 0), 0)
            with instance(name, notify=False) as automatic:
                self.assertIsNone(automatic)
            self.assertEqual(win32event.WaitForSingleObject(first, 0), win32event.WAIT_TIMEOUT)
            with instance(name + ".Admin") as other:
                self.assertIsNotNone(other)
        with instance(name) as relaunched:
            self.assertIsNotNone(relaunched)
