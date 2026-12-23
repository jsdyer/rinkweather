"""Rebuild the rink calendar from the city CSV and daily federal weather observations."""

import argparse, csv, io, hashlib, gzip, json, re
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
from urllib.request import Request, urlopen

OUT = Path(__file__).resolve().parents[1] / "web/data"
CSV = "https://donnees.montreal.ca/dataset/225ac315-49fe-476f-95bd-a1ce1648a98c/resource/f1381e6d-07c2-4731-ae21-30f099403294/download/l29-patinoire.csv"
API = "https://api.weather.gc.ca/collections/climate-daily/items"
FIELDS = "ARRONDISSEMENT PATINOIRE DATE_TRS OUVERT DÉBLAYÉ ARROSÉ RESURFACÉ".split()


def get(url):
    with urlopen(
        Request(
            url,
            headers={
                "User-Agent": "CoolCode.ca Rink Weather (+https://coolcode.ca/rinkweather/)"
            },
        ),
        timeout=150,
    ) as r:
        b = r.read(100000001)
    if len(b) > 100000000:
        raise ValueError("Review larger source")
    return b


def rink(name):
    return (
        bool(
            re.search(
                r"patinoire|patinage|(?:anneau|carré|rond) de glace|sentier glacé|^pat\. avec bandes",
                name,
                re.I,
            )
        )
        and "ski" not in name.lower()
    )


def winter(d):
    return d.year - int(d.month <= 4)


def grid(y):
    d = date(y, 11, 1)
    while d.month not in (5,):
        yield d
        d += timedelta(days=1)


def parse(raw):
    rows = csv.reader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig"))
    if next(rows) != FIELDS:
        raise ValueError("Review changed city columns")
    series = {}
    outside = other = kept = 0
    low = date.max
    high = date.min
    for row in rows:
        if len(row) != 7 or row[3] not in ("", "0", "1"):
            raise ValueError("Review new report format")
        borough, name, t, flag, *_ = row
        if not rink(name):
            other += 1
            continue
        day = datetime.strptime(t, "%Y-%m-%d %H:%M:%S").date()
        if 5 <= day.month <= 10:
            outside += 1
            continue
        low = min(day, low)
        high = max(day, high)
        kept += 1
        days = series.setdefault((borough, name), {}).setdefault(winter(day), {})
        days[day] = days.get(day, 0) | {"": 4, "0": 1, "1": 2}[flag]
    if not series:
        raise ValueError("No skating records")
    # A blank with an explicit report keeps the report and its blank flag.
    codes = ".COMUcom"
    records = []
    for (borough, name), years in sorted(series.items()):
        key = hashlib.sha256((borough + "\n" + name).encode()).hexdigest()[:12]
        records.append(
            dict(
                id=key,
                borough=borough,
                name=name,
                years={
                    y: "".join(codes[days.get(d, 0)] for d in grid(y))
                    for y, days in sorted(years.items())
                },
            )
        )
    if len({r["id"] for r in records}) != len(records):
        raise ValueError("ID collision")
    return records, dict(
        first=str(low),
        last=str(high),
        outside=outside,
        other=other,
        reports=kept,
        count=len(records),
    )


def weather(doc, station, out):
    if doc.get("numberMatched") != len(doc["features"]) or not doc["features"]:
        raise ValueError("Incomplete daily series. Review pagination.")
    for f in doc["features"]:
        p = f["properties"]
        day = date.fromisoformat(p["LOCAL_DATE"][:10])
        if str(p["CLIMATE_IDENTIFIER"]) != station:
            raise ValueError("Unexpected station")
        if 5 <= day.month <= 10:
            continue
        if day in out:
            raise ValueError("Overlapping daily weather records")
        vals = [p[k + "_TEMPERATURE"] for k in ["MIN", "MEAN", "MAX"]]
        if any(x is not None and not -90 < x < 70 for x in vals):
            raise ValueError("Review temperatures")
        out[day] = vals + [station]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--folder", type=Path, help="Saved rink.csv and station-ID.json files"
    )
    folder = parser.parse_args().folder
    cfg = json.loads((OUT / "settings.json").read_text())
    raw = (folder / "rink.csv").read_bytes() if folder else get(CSV)
    records, info = parse(raw)
    stationData = {}
    urls = []
    end = date(winter(date.fromisoformat(info["last"])) + 1, 4, 30)
    for station, start, stop in cfg["stations"]:
        url = f"{API}?CLIMATE_IDENTIFIER={station}&datetime={start}/{stop or end}&limit={5000 if stop else 6000}&f=json"
        urls.append(url)
        weather(
            json.loads(
                (folder / (station + ".json")).read_bytes() if folder else get(url)
            ),
            station,
            stationData,
        )
    years = range(
        winter(date.fromisoformat(info["first"])),
        winter(date.fromisoformat(info["last"])) + 1,
    )
    temps = {y: [stationData.get(d) for d in grid(y)] for y in years}
    if any(not any(vals) for vals in temps.values()):
        raise ValueError("Review missing weather season")
    if (OUT / "status.json").exists():
        old = json.loads((OUT / "status.json").read_text())
        if info["last"] < old["last"] or info["reports"] < 0.95 * old["reports"]:
            raise ValueError("Earlier or truncated archive")
    packed = gzip.compress(
        json.dumps(
            dict(rinks=records, weather=temps),
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode(),
        mtime=0,
    )
    name = "calendar-" + hashlib.sha256(packed).hexdigest()[:16] + ".json.gz"
    info.update(
        source=CSV,
        sha256=hashlib.sha256(raw).hexdigest(),
        weather=urls,
        file=name,
        checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    (OUT / name).write_bytes(packed)
    (OUT / "status.json").write_text(json.dumps(info, indent=2) + "\n")
    for f in OUT.glob("calendar-*.json.gz"):
        if f.name != name:
            f.unlink()
    print(info)
    if not folder:
        # Independent archive. An NCC outage must not block a valid city refresh.
        from rideau import append_snapshot
        try:
            append_snapshot(OUT, get)
        except (OSError, KeyError, TypeError, ValueError, OverflowError) as error:
            print(f"::warning::Keeping previous Rideau archive ({type(error).__name__})")


if __name__ == "__main__":
    main()
