"""Add an NCC layer snapshot to the local archive and render it offline."""
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import re

LAYER = ("https://services2.arcgis.com/WLyMuW006nKOfa5Z/arcgis/rest/services/"
         "NCC_Rideau_Canal_Skateway_Ice_condition/FeatureServer/0")
QUERY = (LAYER + "/query?where=1%3D1&outFields=ID%2CStatus%2CFrom_%2CTo_%2CLength_KM"
         "&returnGeometry=false&f=json")
HEADER = ["retrieved_utc", "layer_data_edited_utc", "id", "from", "to", "length_km", "status"]
IDS = list(range(1, 15))
LENGTH = re.compile(r"([0-9]+(?:\.[0-9]+)?) km")


def label(value):
    if (not isinstance(value, str) or not value.strip() or not value.strip()[0].isalpha()
            or len(value) > 60 or not value.isprintable()):
        raise ValueError("Unexpected Rideau field")
    return value.strip()


def snapshot(metadata, data, retrieved):
    edited = datetime.fromtimestamp(metadata["editingInfo"]["dataLastEditDate"] / 1000, timezone.utc)
    if edited > retrieved or data.get("exceededTransferLimit"):
        raise ValueError("Review Rideau dates and pagination")
    rows = []
    for feature in data["features"]:
        section = feature["attributes"]
        length = LENGTH.fullmatch(section["Length_KM"])
        if not length or not 0 < float(length[1]) < 10 or type(section["ID"]) is not int:
            raise ValueError("Review Rideau section ID and length")
        rows.append([retrieved.isoformat(timespec="seconds"), edited.isoformat(timespec="milliseconds"),
                     section["ID"], label(section["From_"]), label(section["To_"]),
                     length[1], label(section["Status"])])
    rows.sort(key=lambda r: r[2])
    if [r[2] for r in rows] != IDS:
        raise ValueError("Changed or incomplete Rideau section list")
    return rows


def read_archive(path):
    with path.open(encoding="utf-8", newline="") as src:
        reader = csv.reader(src)
        if next(reader, []) != HEADER:
            raise ValueError("Review Rideau archive columns")
        groups = defaultdict(list)
        for retrieved, edited, number, start, end, length, status in reader:
            groups[retrieved].append((edited, int(number), start, end, length, status))
    for retrieved, sections in groups.items():
        stamps = {row[0] for row in sections}
        if (len(stamps) != 1 or [row[1] for row in sections] != IDS
                or datetime.fromisoformat(sections[0][0]) > datetime.fromisoformat(retrieved)):
            raise ValueError("Incomplete Rideau snapshot")
    if not groups:
        raise ValueError("Empty Rideau archive")
    return groups


def append_snapshot(folder, get):
    path = folder / "rideau.csv"
    prior = read_archive(path) if path.exists() else {}
    metadata = json.loads(get(LAYER + "?f=pjson"))
    payload = json.loads(get(QUERY))
    rows = snapshot(metadata, payload, datetime.now(timezone.utc))
    if prior:
        last = max(prior)
        if rows[0][0] <= last or rows[0][1] < prior[last][0][0]:
            raise ValueError("Earlier Rideau snapshot")
    tmp = path.with_suffix(".tmp")
    try:
        tmp.write_bytes(path.read_bytes() if prior else b"")
        with tmp.open("a", encoding="utf-8", newline="") as dst:
            writer = csv.writer(dst, lineterminator="\n")
            if not prior:
                writer.writerow(HEADER)
            writer.writerows(rows)
        read_archive(tmp)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    print("Recorded", len(rows), "Rideau sections at", rows[0][0])


def build_rideau(stage):
    archive = read_archive(stage / "data/rideau.csv")
    latest = max(archive)
    status_data = {
        "retrieved_utc": latest,
        "layer_data_edited_utc": archive[latest][0][0],
        "sections": len(archive[latest]),
    }
    (stage / "data/rideau-status.json").write_text(
        json.dumps(status_data, indent=2) + "\n", encoding="utf-8")
    blocks = []
    for retrieved, rows in sorted(archive.items(), reverse=True):
        checked = datetime.fromisoformat(retrieved).strftime("%Y-%m-%d %H:%M UTC")
        edited = datetime.fromisoformat(rows[0][0]).strftime("%Y-%m-%d %H:%M UTC")
        counts = Counter(row[-1] for row in rows)
        summary = " · ".join(f"{escape(status)} ({n})" for status, n in counts.items())
        lines = []
        for _, number, start, end, length, status in rows:
            route = escape(start) if start == end else escape(start) + " to " + escape(end)
            lines.append(f'<tr><th scope="row">{number} · {route}</th>'
                         f'<td>{escape(length)}</td><td>{escape(status)}</td></tr>')
        blocks.append(f"""<details class="canal-date">
<summary>Layer last edited {edited}<br><span>Retrieved {checked}</span></summary>
<p>{summary}. The edit time applies to the whole layer.</p>
<table><thead><tr><th scope="col">Section</th><th scope="col">km</th>
<th scope="col">NCC label</th></tr></thead><tbody>{''.join(lines)}</tbody></table>
</details>""")
    page = stage / "index.html"
    html = page.read_text(encoding="utf-8")
    marker = "<!-- rideau-snapshots -->"
    if html.count(marker) != 1:
        raise ValueError("Missing Rideau archive marker")
    page.write_text(html.replace(marker, "\n".join(blocks)), encoding="utf-8")


if __name__ == "__main__":
    from refresh import OUT, get
    append_snapshot(OUT, get)
