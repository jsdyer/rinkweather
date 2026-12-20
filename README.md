# [Rink Weather](https://coolcode.ca/rinkweather/)

Explore Montréal outdoor skating records, one day at a time. Compare rinks and winters, then see how reported openings lined up with the weather.

<!-- coolcode:guide -->
Choose two Montréal rinks and a winter. Move across the daily squares to compare reports, or drag the temperature cutoff to see how often each rink reported opening on warmer days.
<!-- /coolcode:guide -->

## Sources and interpretation

[Ville de Montréal, Patinoires](https://www.donneesquebec.ca/recherche/dataset/vmtl-patinoires-historique), adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [ECCC daily climate](https://api.weather.gc.ca/collections/climate-daily?f=html), [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada). See web/data/status.json for source URLs, counts, retrieval date, city digest and the gzip JSON filename. The code licence applies to code. Keep source credits with exports.

We filter French facility names for skating, excluding other winter activities. Names can change and the filter may miss unusual names. Exact borough and rink labels define a series. Read November through April in local reporting dates. In each string O and C record explicit open and closed reports, M records both, U only blanks, and a dot means no row. Lowercase also has a blank. Mixed days count once as open. Missing and closed dates break a run. Report frequency and city coverage vary. Partial flags mark the outer edges of the export. Even interior winters can have gaps. Airport observations are [minimum, mean, maximum, station ID] or null, in calendar order. Only a known status and a measured high enter either temperature denominator. No interpolation. These records cannot establish ice safety or predict an opening.

## Expand or customize

Edit web/data/settings.json for exact starting labels, example searches and starting November year. Adjust stations and their non-overlapping dates there. Review any new city format, label rules and station boundaries in scripts/refresh.py. Run `python3 scripts/refresh.py` or pass `--folder DIR` with rink.csv and the two matching station ID JSON responses. Check the date range and counts against the previous manifest. The monthly workflow validates the source shape and saves a new edition, with older exports in Git history. If a query grows beyond its row limit the importer stops for review. Keep the manifest and compressed file together.

## Build, test and publish

Use Python 3.12 and Node 24. The ordinary build requires no network. Install browser test support once with `python3 -m pip install -r tests/browser-requirements.txt` and `python3 -m playwright install chromium`.

```sh
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 tests/browser_smoke.py
python3 -m http.server 8000 --directory dist
```

Commit the reviewed inputs, source, tests, tool.json and this guide. Push main with GitHub Pages set to GitHub Actions. Verify the published link and source dates. In the CoolCode hub follow docs/tool-lifecycle.md, import the guide with `python3 scripts/sync_guides.py --with-manifests --tool rinkweather`, regenerate README and check the catalogue, Worker and watchdog registrations. Assets stay project-relative. The final build adds the shared search navigation.

## Privacy

The browser downloads the same records for every search. The shared counter receives aggregate tool events. Following a link opens its destination. Review the selections in any link you choose to share.

The day reader can step between open reports for the first rink. With two distinct rinks it can also find dates when both reported open, or one reported open and the other closed. Mixed counts as open, consistent with the season totals. Blank and absent reports never count as closed. Previous and Next wrap within the selected winter. The share link includes the selected date. Use the daily calendar or slider to inspect any date, including one without an observation.
