import argparse
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pilot

APP = "org.example.mobile"
FOCUS = "mCurrentFocus=null\nmCurrentFocus=Window{12 u0 " + APP + "/.Home}"
XML = ('<hierarchy><node text="Home" package="' + APP + '" enabled="true" '
       'clickable="true" bounds="[10,10][40,40]"/></hierarchy>dumped')


class Checks(unittest.TestCase):
    def test_virtual_display(self):
        self.assertIn(APP, pilot.foreground(FOCUS, APP))
        for malformed in ("", FOCUS + "\n" + FOCUS, FOCUS.replace(APP, APP + ".other")):
            with self.assertRaises(pilot.Stop):
                pilot.foreground(malformed, APP)

    def test_no_password_or_disabled(self):
        for extra in ('password="true"', 'enabled="false"', 'visible-to-user="false"'):
            xml = XML.replace('enabled="true"', extra if extra.startswith("enabled")
                              else 'enabled="true" ' + extra)
            self.assertEqual(pilot.parse(xml, APP, "Home"), [])

    def test_duplicates(self):
        target = pilot.parse(XML, APP, "Home")
        self.assertEqual(pilot.unique_tab(target), (25, 25))
        self.assertEqual(pilot.unique_tab(target + [(12, 12, 20, 20, False)]), (25, 25))
        for bad in ([], target * 2, target + [(60, 70, 90, 120, False)]):
            with self.assertRaises(pilot.Stop):
                pilot.unique_tab(bad)

    def simulate(self, screens, taps, label="Home", tap=True):
        def fake(*args):
            if args[:1] == ("-d",):
                return "usb-demo"
            if args[-1] == "get-state":
                return "device"
            if "dumpsys" in args:
                return FOCUS
            if "uiautomator" in args:
                return screens.pop(0)
            if "input" in args:
                taps.append(args[-2:])
                return ""
            raise AssertionError("Unexpected command")
        with patch.object(pilot, "adb", fake), patch.object(pilot.time, "sleep"):
            return pilot.run(argparse.Namespace(package=APP, label=label,
                                                tap=tap, expect="Profile"))

    def test_read_only(self):
        taps = []
        self.assertEqual(self.simulate([XML], taps, tap=False)["matches"], 1)
        self.assertEqual(taps, [])

    def test_block_submit_and_motion(self):
        taps = []
        for label, pages in [("提交", [XML]), ("Home", [XML, XML, XML.replace("40", "45")]),
                             ("Home", [XML, XML.replace("Home", "Profile")])]:
            with self.assertRaises(pilot.Stop):
                self.simulate(pages, taps, label=label)
        self.assertEqual(taps, [])

    def test_one_tap(self):
        taps = []
        self.assertTrue(self.simulate([XML] * 3 + [XML.replace("Home", "Profile")],
                                      taps)["expected_label_visible"])
        self.assertEqual(taps, [("25", "25")])

    def test_failed_verification_never_retries(self):
        taps = []
        with self.assertRaises(pilot.Stop):
            self.simulate([XML] * 4, taps)
        self.assertEqual(len(taps), 1)


if __name__ == "__main__":
    unittest.main()
