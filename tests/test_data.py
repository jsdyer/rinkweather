import unittest, json, gzip, hashlib
from pathlib import Path
from scripts.refresh import parse, FIELDS, grid, weather


class Data(unittest.TestCase):
    def test_new_park(self):
        header = ",".join(FIELDS) + "\n"
        raw = (
            header
            + "".join(
                "A,Patinoire test,2024-02-29 12:00:00," + x + ",,,\n"
                for x in ("1", "0", "1", "")
            )
            + "A,Ski de patin,2024-02-29 12:00:00,1,,,\n"
        )
        rows, info = parse(raw.encode())
        self.assertEqual(info["other"], 1)
        self.assertEqual(rows[0]["years"][2023].count("m"), 1)
        with self.assertRaises(ValueError):
            parse(raw.replace("OUVERT", "NEW").encode())
        with self.assertRaises(ValueError):
            weather({"numberMatched": 1, "features": []}, "x", {})

    def test_calendar(self):
        root = Path(__file__).resolve().parents[1] / "web/data"
        meta = json.loads((root / "status.json").read_text())
        b = (root / meta["file"]).read_bytes()
        self.assertIn(hashlib.sha256(b).hexdigest()[:16], meta["file"])
        data = json.loads(gzip.decompress(b))
        self.assertEqual(len(data["rinks"]), meta["count"])
        for r in data["rinks"]:
            for y, s in r["years"].items():
                self.assertEqual(len(s), len(list(grid(int(y)))))
                self.assertEqual(len(s), len(data["weather"][y]))
                self.assertFalse(set(s) - set(".COMUcom"))
