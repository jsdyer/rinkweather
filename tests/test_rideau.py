from datetime import datetime, timezone
import json
from shutil import copyfile
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.rideau import append_snapshot, read_archive, snapshot, build_rideau, LAYER, QUERY


class Rideau(unittest.TestCase):
    def setUp(self):
        self.meta = {"editingInfo": {"dataLastEditDate": 1772679757286}}
        self.checked = datetime(2026, 12, 23, tzinfo=timezone.utc)
        self.payload = {"features": [{"attributes": {
            "From_": "A", "To_": "B", "ID": n, "Status": "Walking Only (Skateway closed) ",
            "Length_KM": "0.42 km"}} for n in reversed(range(1, 15))]}

    def test_preserves_dates_ids_labels_and_lengths(self):
        rows = snapshot(self.meta, self.payload, self.checked)
        self.assertEqual(rows[0], ["2026-12-23T00:00:00+00:00", "2026-03-05T03:02:37.286+00:00",
                                  1, "A", "B", "0.42", "Walking Only (Skateway closed)"])
        archive = read_archive(Path(__file__).resolve().parents[1] / "web/data/rideau.csv")
        self.assertEqual(len(archive[min(archive)]), 14)

    def test_freshness_tracks_the_last_retrieval_not_build_time(self):
        with TemporaryDirectory() as folder:
            stage = Path(folder)
            (stage / "data").mkdir()
            (stage / "index.html").write_text("<!-- rideau-snapshots -->")
            archive = stage / "data/rideau.csv"
            copyfile(Path(__file__).resolve().parents[1] / "web/data/rideau.csv", archive)
            groups = read_archive(archive)
            latest = max(groups)
            build_rideau(stage)
            status = json.loads((stage / "data/rideau-status.json").read_text())
            self.assertEqual(status, {"retrieved_utc": latest, "layer_data_edited_utc": groups[latest][0][0],
                                      "sections": 14})

    def test_bad_source_preserves_archive(self):
        def get(url):
            return json.dumps({LAYER + "?f=pjson": self.meta, QUERY: self.payload}[url])

        with TemporaryDirectory() as folder:
            path = Path(folder) / "rideau.csv"
            append_snapshot(path.parent, get)
            good = path.read_bytes()
            attr = self.payload["features"][0]["attributes"]
            for name, bad in [("ID", 1), ("Length_KM", "3 miles"), ("Status", "=X")]:
                original = attr[name]
                attr[name] = bad
                with self.assertRaises(ValueError):
                    append_snapshot(path.parent, get)
                attr[name] = original
            self.payload["features"].pop()
            with self.assertRaises(ValueError):
                append_snapshot(path.parent, get)
            self.assertEqual(good, path.read_bytes())
