"""Independent checks on the curated seasons, including records behind the prose."""
from datetime import date, timedelta
import gzip
from html import unescape
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, build
from skating import build_skating


class Skating(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        # Build outside the workspace so the tests cannot replace a local preview.
        root = Path(cls.tmp.name)
        shutil.copytree(ROOT / "web", root / "web")
        for name in ["tool.json", "README.md"]:
            shutil.copy(ROOT / name, root / name)
        build(root)
        cls.site = root / "dist"
        cls.tool = json.loads((root / "tool.json").read_text())
        data = cls.site / "data"
        meta = json.loads((data / "status.json").read_text())
        archive = json.loads(gzip.decompress((data / meta["file"]).read_bytes()))
        cls.rinks = {r["id"]: r["years"] for r in archive["rinks"]}
        cls.weather = archive["weather"]

    def page(self, slug):
        return (self.site / "skating" / slug / "index.html").read_text()

    def test_crawl_and_replays(self):
        home = (self.site / "index.html").read_text()
        pages = [entry["path"] for entry in self.tool["use_cases"]]
        titles, descriptions = set(), set()
        for path in pages:
            self.assertIn(f'href="./{path}"', home)
            html = (self.site / path / "index.html").read_text()
            self.assertEqual(1, html.count('rel="canonical"'))
            self.assertIn(f'rel="canonical" href="https://coolcode.ca/rinkweather/{path}"', html)
            self.assertEqual(1, html.count("tool-metrics.js"))
            self.assertNotIn("noindex", html)
            self.assertIn("https://montreal.ca/en/outdoor-skating-rinks-conditions", html)
            titles.add(re.search(r"<title>(.*?)</title>", html)[1])
            descriptions.add(re.search(r'name="description" content="(.*?)"', html)[1])
            for other in pages:
                if other != path:
                    self.assertIn(f'href="../../{other}"', html)
            replays = re.findall(r'href="../../#([^"]+)"', html)
            self.assertTrue(replays)
            for query in replays:
                args = parse_qs(unescape(query), keep_blank_values=True)
                y = args["winter"][0]
                day = date.fromisoformat(args["date"][0])
                i = (day - date(int(y), 11, 1)).days
                for key in ["first", "second"]:
                    rid = args[key][0]
                    if key == "first" or rid:
                        self.assertTrue(0 <= i < len(self.rinks[rid][y]))
        self.assertEqual((4, 4, 4), (len(pages), len(titles), len(descriptions)))

    def test_reported_days(self):
        pond, boards = [self.rinks[k]["2023"].upper() for k in ("11dd0867c9bc", "fcab804145b9")]
        self.assertEqual(17, sum(x == "U" and y in "OM" for x, y in zip(pond, boards)))
        self.assertIn("17 days later", self.page("parc-la-fontaine-pond"))
        holidays = "".join(self.rinks["675504aaedd4"][str(y)][53:63] for y in range(2020, 2025)).upper()
        self.assertEqual((41, 2, 7), tuple(sum(s in group for s in holidays) for group in ["OM", "C", "U."]))
        self.assertEqual("OCO", holidays[20:23])
        self.assertEqual(".", holidays[28])
        self.assertIn("41 of 50", self.page("beaver-lake-holidays"))
        warm = self.page("esplanade-tranquille")
        self.assertIn("126 of 129", warm)
        self.assertIn("18.8 °C", warm)
        self.assertIn("229 warm dates", " ".join(warm.split()))
        counts = {key: 0 for key in ("open", "closed", "unknown")}
        for y in ("2022", "2023", "2024"):
            for report, obs in zip(self.rinks['cb6b794af975'][y], self.weather[y]):
                if obs and obs[2] is not None and obs[2] > 0:
                    status = report.upper()
                    counts["open" if status in "OM" else "closed" if status == "C" else "unknown"] += 1
        self.assertEqual(counts, {"open": 126, "closed": 3, "unknown": 229})
        jarry = self.page("parc-jarry-weekends")
        self.assertIn("6 weekends in 2024–25, up from 3", jarry)
        for key in ["0c2f2a0629e4", "80aa207011a9"]:
            self.assertEqual("OU", self.rinks[key]["2024"][106:108].upper())
        for pair in re.findall(r'date=(\d{4}-\d{2}-\d{2})&amp;threshold', jarry)[:-1]:
            sat = date.fromisoformat(pair)
            self.assertEqual(sat.weekday(), 5)
            for day in (sat, sat + timedelta(days=1)):
                y = day.year - (day.month < 5)
                for key in ["0c2f2a0629e4", "80aa207011a9"]:
                    code = self.rinks[key][str(y)][(day-date(y, 11, 1)).days]
                    self.assertIn(code.upper(), "OM")

    def test_no_arbitrary_output_paths(self):
        with self.assertRaisesRegex(ValueError, "one-to-one"):
            build_skating(self.site, dict(self.tool, use_cases=[{"path": "../elsewhere/"}]))
