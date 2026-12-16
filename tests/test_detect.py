import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skill" / "scripts"))
from detect_new_project import should_fire  # noqa: E402

HOUSE = ["viewing", "receipt", "payment request", "lease", "appraisal", "enquiry"]

FIRE = [
    "make me a website for my bakery",
    "design a leaflet for a car wash",
    "build a snake game",
    "create a logo",
    "ok can u make an extension",
    "set up a dashboard for my sales",
    "Draft a pitch deck for investors",
    "lets build a discord bot",
]
SILENT = [
    "what is a REST API",
    "fix the typo in index.html",
    "viewing email for Unit 3",
    "draft a receipt for Ali",
    "make it bigger",
    "set up the printer",
    "how do I make a website",
    "change the logo colour",
    "make the button blue on the landing page",
    "send me the thumbnail",
    "improve the website copy",
    "push it live",
]


class Detect(unittest.TestCase):
    def test_fires(self):
        for p in FIRE:
            with self.subTest(p=p):
                self.assertTrue(should_fire(p, HOUSE))

    def test_silent(self):
        for p in SILENT:
            with self.subTest(p=p):
                self.assertFalse(should_fire(p, HOUSE))


if __name__ == "__main__":
    unittest.main()
