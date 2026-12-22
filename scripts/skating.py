"""Small, dated Montréal skating studies from the day reader's own records."""
from dataclasses import dataclass
from datetime import date, timedelta
from html import escape
import gzip
import json
import re
from urllib.parse import urlencode

CITY = "https://montreal.ca/en/"
STATUS = CITY + "outdoor-skating-rinks-conditions"
OPEN = {"O", "M"}
KNOWN = OPEN | {"C"}
# Fixed comparison window. Review the text, source coverage and tests together
# before adding a winter. Other seasons remain available in the day reader.
YEARS = range(2020, 2025)


@dataclass(frozen=True)
class Day:
    when: date
    a: str
    b: str
    high: float | None


def winter(data, ids, year):
    start = date(year, 11, 1)
    n = (date(year + 1, 5, 1) - start).days
    labels = {r["id"]: r for r in data["rinks"]}
    a = labels[ids[0]]["years"][str(year)].upper()
    b = labels[ids[1]]["years"][str(year)].upper() if len(ids) > 1 else "." * n
    weather = data["weather"][str(year)]
    if not len(a) == len(b) == len(weather) == n or set(a + b) - KNOWN - {".", "U"}:
        raise ValueError(f"Review skating archive coverage for {year}")
    return [Day(start + timedelta(days=i), x, y, w[2] if w else None)
            for i, (x, y, w) in enumerate(zip(a, b, weather))]


def label(year):
    return f"{year}–{str(year + 1)[2:]}"


def short(day):
    return f"{day.when:%b} {day.when.day}"


def replay(ids, day, text=None, threshold=0):
    year = day.when.year - (day.when.month < 5)
    args = urlencode(dict(first=ids[0], second=ids[1] if len(ids) > 1 else "",
                          winter=year, date=day.when.isoformat(), threshold=threshold))
    return f'<a href="../../#{escape(args)}">{escape(text or short(day))}</a>'


def grid(title, heads, rows):
    cols = "".join(f'<th scope="col">{name}</th>' for name in heads)
    lines = [f'<tr><th scope="row">{key}</th>' +
             "".join(f"<td>{val}</td>" for val in vals) + "</tr>" for key, *vals in rows]
    return (f'<table><caption>{title}</caption><thead><tr>{cols}</tr></thead>'
            f'<tbody>{"".join(lines)}</tbody></table>')


def pond(ids, seasons):
    dates, counts = [], []
    for y, days in seasons.items():
        pond_open = [d for d in days if d.a in OPEN]
        boards = [d for d in days if d.b in OPEN]
        start, other = pond_open[0], boards[0]
        dates.append((label(y), replay(ids, start), replay(ids, other),
                      f"{(start.when - other.when).days} d"))
        counts.append((label(y), len(pond_open), len(boards),
                       sum(d.a not in KNOWN for d in boards)))
    days = seasons[2024]
    first = next(d for d in days if d.a in OPEN)
    boards = next(d for d in days if d.b in OPEN)
    return (
        f'In 2024–25, the large hockey rink first showed open on {short(boards)}. '
        f'The pond’s first open report came {(first.when-boards.when).days} days later, on {short(first)}. '
        'For a free skate on the pond, look for the city’s Étang listing.',
        f"""<h2>Which ice are you looking for?</h2>
        <p>The pond is along Avenue du Parc-La Fontaine. The large rink with boards is near
        Centre Calixa-Lavallée by Rue Rachel Est. A hockey rink opening tells you little about the pond.
        Compare their first open reports in each winter below.</p>"""
        + grid("First open reports and days between them",
               ["Winter", "Pond", "Hockey", "Gap"], dates)
        + """<p>Select a date to see both reports. December belongs to the first calendar year
        in each row, January and February to the second. A delayed report can widen the gap.</p>
        <h2>What the missing days change</h2>"""
        + grid("Open reports by surface and days when the hockey rink showed open with no known pond status",
               ["Winter", "Pond", "Hockey", "Pond unknown"], counts)
        + """<p>In 2023–24, all 17 dates when the large rink showed open without an open pond
        report had blank pond entries. Counting those as closures would invent 17 results.
        The two open-day totals alone can hide that difference.</p>""")


def holidays(ids, seasons):
    code = {"O": "Open", "M": "Mixed", "C": "Closed", ".": "Absent", "U": "Blank"}
    selected = {y: [d for d in days if date(y, 12, 24) <= d.when <= date(y+1, 1, 2)]
                for y, days in seasons.items()}
    total = [d for days in selected.values() for d in days]
    opened = sum(d.a in OPEN for d in total)
    closed = sum(d.a == "C" for d in total)
    rows = [(label(y), replay(ids, days[1], code[days[1].a]), replay(ids, days[8], code[days[8].a]),
             f"{sum(d.a in OPEN for d in days)} / 10") for y, days in selected.items()]
    # Row-level links keep individual holiday dates addressable without a wide calendar.
    details = []
    for y, days in reversed(selected.items()):
        cells = "".join(f'<li class="state-{d.a if d.a != "." else "none"}">'
                        f'{replay(ids, d)}<strong>{code[d.a]}</strong></li>' for d in days)
        details.append(f"<details><summary>{label(y)} · 10 daily reports and gaps</summary>"
                       f'<ul class="days">{cells}</ul></details>')
    return (
        f'Montréal recorded an opening on {opened} of {len(total)} holiday dates at the refrigerated '
        f'rink at Lac aux Castors. It recorded {closed} closures and left '
        f'{len(total)-opened-closed} dates without a known status. These records cover the rink beside Beaver Lake.',
        """<h2>Christmas Day or New Year’s Day?</h2>
        <p>Check the two holidays separately. The 10-day count includes every date
        from Christmas Eve through January 2. Follow either holiday to see the day’s air temperature.</p>"""
        + grid("Mount Royal · refrigerated rink, December 24 to January 2",
               ["Winter", "Dec 25", "Jan 1", "Days open¹"], rows)
        + """<p>¹ Dates with at least one open report. “Blank” means the city filed a row
        without a status. “Absent” means no row. Neither establishes a closure.</p>
        <h2>Pick a date during the break</h2>
        <p>In 2022–23 the city reported a Christmas Day closure between open reports
        on December 24 and 26. New Year’s Day has no row that winter. Expand a winter to
        check the surrounding dates.</p>""" + "".join(details)
        + """<p>Use the refrigerated rink listing when checking today’s conditions.
        The archive says nothing about skating on the lake surface or the hours of the rental counter.</p>""")


def warm(ids, seasons):
    days = [d for season in seasons.values() for d in season if d.high is not None and d.high > 0]
    opened = [d for d in days if d.a in OPEN]
    closed = [d for d in days if d.a == "C"]
    peak = max(opened, key=lambda d: d.high)
    counter = max(closed, key=lambda d: d.high)
    rows = []
    for low, high in [(0, 5), (5, 10), (10, float("inf"))]:
        part = [d for d in days if low < d.high <= high]
        rows.append((f"Over {low} to {high}" if high != float("inf") else f"Over {low}",
                     sum(d.a in OPEN for d in part), sum(d.a == "C" for d in part),
                     sum(d.a not in KNOWN for d in part)))
    dates = []
    for y, winter_days in seasons.items():
        known = [d for d in winter_days if d.high is not None and d.high > 0 and d.a in KNOWN]
        active = [d for d in known if d.a in OPEN]
        record = max(active, key=lambda d: d.high)
        dates.append((label(y), f"{len(active)} / {len(known)}", replay(ids, record, threshold=10),
                      f"{record.high:g} °C"))
    return (
        f'Yes. On {short(peak)}, {peak.when.year}, the city recorded an opening at this downtown '
        f'refrigerated rink and Montréal-Trudeau reached {peak.high:g} °C. '
        'The report and the daily high may be hours apart.',
        f"""<h2>How often did the rink report opening above zero?</h2>
        <p>Over three winters, {len(opened)} of {len(opened)+len(closed)} dates with an airport high above
        freezing and a known rink status had an open report. Another {len(days)-len(opened)-len(closed)}
        warm dates had no known status. The November–April window includes weeks outside the skating season.</p>"""
        + grid("Dates by daily maximum air temperature, 2022–23 to 2024–25",
               ["High (°C)", "Open", "Closed", "Unknown"], rows)
        + """<p>The lower edge of each band is excluded. A high of exactly 5 °C goes in the first row.
        Missing measurements enter no band.</p><h2>Warmest day with an open report</h2>"""
        + grid("Open reports on known days above zero, and each winter’s warmest open report",
               ["Winter", "Open / known", "Date", "High"], dates)
        + f"""<p>Compare {replay(ids, counter, f'{short(counter)}, {counter.when.year}')}
        (closed report, daily high {counter.high:g} °C) with {replay(ids, peak, f'{short(peak)}, {peak.when.year}')}
        (open report, daily high {peak.high:g} °C). A warmer day can have an open report even after a cooler day had a closure.
        The measurements come from the airport, away from the rink. They cannot tell you the ice
        temperature or why staff made a decision.</p>
        <p>Select a warmest date above and look under “Weather experiment” for the 10 °C cutoff.
        Move it to zero to reproduce the open and known counts.</p>""")


def weekends(ids, seasons):
    def both(d):
        return d.a in OPEN and d.b in OPEN

    rows, calendars = [], []
    for y, days in seasons.items():
        pairs = [(a, b) for a, b in zip(days, days[1:]) if a.when.weekday() == 5]
        hits = [(a, b) for a, b in pairs if both(a) or both(b)]
        full = sum(both(a) and both(b) for a, b in hits)
        rows.append((label(y), len(hits), full,
                     sum(d.a in OPEN and d.b in OPEN for pair in hits for d in pair)))
        links = ", ".join(replay(ids, a, f"{short(a)}–{short(b) if a.when.month!=b.when.month else b.when.day}")
                          for a, b in hits if both(a) and both(b))
        calendars.append(f"<li><strong>{label(y)}</strong> {links or 'None'}</li>")
    return (
        f'Both Jarry Park hockey rinks showed open on Saturday and Sunday for {rows[-1][2]} weekends '
        f'in 2024–25, up from {rows[-2][2]} the previous winter. '
        'This counts the north and south rinks with boards. The public skating rink has a separate listing.',
        """<h2>What if you could go either day?</h2>
        <p>“Either day” counts a weekend once when both rinks reported open on at least one shared day.
        “Both days” requires four open reports across the two rinks and two dates.
        The last column counts individual Saturdays and Sundays when both reported open.</p>"""
        + grid("Matched open reports at the north and south rinks",
               ["Winter", "Either day", "Both days", "Total days"], rows)
        + """<h2>Weekends with four open reports</h2>
        <p>Choose a weekend to open its Saturday in the day reader. Move the slider one day
        forward for Sunday. December falls in the first year shown.</p>"""
        + '<ul class="weekends">' + "".join(reversed(calendars)) + "</ul>"
        + f"""<p>For example, {replay(ids, next(d for d in seasons[2024] if d.when==date(2025,2,15)), 'February 15, 2025')}
        had two open reports. Sunday’s entries were blank, so the weekend qualifies for the first column only.
        These reports give no guarantee the rinks were open at the same hour or available for a game.</p>""")


@dataclass(frozen=True)
class Guide:
    title: str
    question: str
    description: str
    place: str
    ids: tuple
    render: object
    first_year: int = YEARS.start


GUIDES = {
    "parc-la-fontaine-pond": Guide(
        "Parc La Fontaine pond skating dates in Montréal",
        "When did the pond at Parc La Fontaine open for skating?",
        "Compare the first open reports for Montréal’s La Fontaine pond and large hockey rink over five winters. Check which surface to look up before you skate.",
        "places/parc-la-fontaine-pond-skating-rink",
        ("11dd0867c9bc", "fcab804145b9"), pond),
    "beaver-lake-holidays": Guide(
        "Beaver Lake holiday skating in Montréal",
        "Was the Beaver Lake rink open over the holidays?",
        "Look up Christmas and New Year’s skating reports at Mount Royal’s refrigerated rink. Explore each date from December 24 to January 2 over five winters.",
        "places/parc-du-mont-royal",
        ("675504aaedd4",), holidays),
    "esplanade-tranquille": Guide(
        "Esplanade Tranquille skating above 0 °C in Montréal",
        "Has Esplanade Tranquille opened above freezing?",
        "Match three winters of outdoor rink reports at Esplanade Tranquille to Montréal airport highs. See warm days with open reports, closures and gaps.",
        "articles/esplanade-tranquille-unique-public-space-heart-downtown-19223",
        ("cb6b794af975",), warm, 2022),
    "parc-jarry-weekends": Guide(
        "Parc Jarry weekend skating and hockey in Montréal",
        "Which weekends saw both Parc Jarry hockey rinks open?",
        "Find weekends with matching open reports on Montréal’s north and south Parc Jarry hockey rinks. Inspect both days of each weekend across five winters.",
        "places/parc-jarry",
        ("0c2f2a0629e4", "80aa207011a9"), weekends),
}


def links(entries, current=None, prefix="./"):
    return '<ul class="skate-links">' + "".join(
        f'<li><a href="{prefix}{e["path"]}">{escape(e["title"])}</a></li>'
        for e in entries if e["path"] != current) + '</ul>'


def page(guide, manifest, data, tool, path):
    ids = guide.ids
    seasons = {y: winter(data, ids, y) for y in YEARS if y >= guide.first_year}
    summary, article = guide.render(ids, seasons)
    source_labels = {r["id"]: r for r in data["rinks"]}
    names = "".join(f'<li lang="fr-CA">{escape(source_labels[key]["name"])} · '
                    f'{escape(source_labels[key]["borough"])}</li>' for key in ids)
    url = "https://coolcode.ca/rinkweather/" + path
    title = escape(guide.title) + " | Rink Weather"
    desc = escape(guide.description)
    return f"""<!doctype html>
<html lang="en-CA"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="article">
<link rel="icon" href="../../mark.svg">
<link rel="stylesheet" href="../../common.css">
<link rel="stylesheet" href="../../style.css">
<link rel="stylesheet" href="../../skating.css">
<script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script>
</head>
<body data-tool-id="rinkweather">
<a class="skip" href="#main">Skip to content</a>
<header><a href="../../"><img src="../../mark.svg" width="34" height="34" alt="">Rink Weather</a>
<nav aria-label="Guide"><a href="#method">Sources</a><a href="https://coolcode.ca/">CoolCode.ca</a></nav></header>
<main id="main" data-no-coolcode-discovery>
<div class="intro">
<div class="kicker">Montréal · {label(guide.first_year)} to {label(YEARS[-1])}</div>
<h1>{escape(guide.question)}</h1>
<p class="lead">{summary}</p>
<p data-coolcode-commitments><small>No CoolCode account · No ads ·
<a href="/about/#our-commitments">How CoolCode works</a></small></p>
</div>
<aside class="note"><strong>Skating today?</strong>
<a href="{STATUS}">Check Montréal’s current ice conditions</a> or
<a href="{CITY + guide.place}">see the city’s location guide</a>.
Historical reports cannot confirm today’s hours or ice safety.</aside>
<article>{article}</article>
<section id="method">
<h2>How to read the records</h2>
<p>Each linked date opens the <a href="../../">Rink Weather day reader</a> with the rink and winter
selected. Use the winter download button there for a CSV of daily statuses and air temperatures.
Look for these labels in the city archive.</p><ul>{names}</ul>
<p>We count each November–April date with at least one open report once, including mixed reports.
A closed day has a closure and no open report. Blank entries alone and missing dates remain unknown.
We never carry yesterday’s status forward. A name change can split the record.</p>
<p>Adapted from <a href="https://www.donneesquebec.ca/recherche/dataset/vmtl-patinoires-historique">Ville de Montréal’s rink archive</a>
(<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>).
The corresponding daily weather comes from
<a href="https://api.weather.gc.ca/collections/climate-daily?f=html">Environment and Climate Change Canada</a>,
Montréal-Trudeau station 7025251, matched by local date
(<a href="https://open.canada.ca/en/open-government-licence-canada">Open Government Licence – Canada</a>).
<a href="../../data/status.json">Source files and queries</a> checked {escape(manifest["checked_at"][:10])}.
This study ends in April {YEARS.stop}. The full tool includes other dates.</p>
</section>
<nav aria-label="More skating guides"><h2>Elsewhere in Montréal</h2>
{links(tool["use_cases"], path, "../../")}</nav>
</main>
<footer>By Jeffrey Dyer · <a href="../../">Explore all rinks</a>
<a href="https://coolcode.ca/report/?tool=rinkweather">Report an issue</a></footer>
</body></html>"""


def build_skating(stage, tool):
    manifest = json.loads((stage / "data/status.json").read_text(encoding="utf-8"))
    if not re.fullmatch(r"calendar-[a-f0-9]{16}\.json\.gz", manifest["file"]):
        raise ValueError("Unexpected calendar file")
    with gzip.open(stage / "data" / manifest["file"], "rt", encoding="utf-8") as src:
        data = json.load(src)
    entries = tool["use_cases"]
    paths = {f"skating/{slug}/": guide for slug, guide in GUIDES.items()}
    if len(entries) != len(paths) or {item["path"] for item in entries} != paths.keys():
        raise ValueError("Skating pages and tool.json links must match one-to-one")
    home = stage / "index.html"
    html = home.read_text(encoding="utf-8")
    marker = "<!-- skating-guides -->"
    if html.count(marker) != 1:
        raise ValueError("Missing skating guide links")
    nav = ('<nav class="skating gap" aria-label="Skating guides">'
           '<h2>Montréal skating by park</h2>' + links(entries) + '</nav>')
    home.write_text(html.replace(marker, nav), encoding="utf-8")
    for path, guide in paths.items():
        directory = stage / path
        directory.mkdir(parents=True)
        (directory / "index.html").write_text(page(guide, manifest, data, tool, path), encoding="utf-8")
