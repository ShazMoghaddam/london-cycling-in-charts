<p align="center">
  <a href="https://shazmoghaddam.github.io/london-cycling-in-charts/">
    <img src="assets/banner.png" alt="London Cycling in Charts: 90+ million hire bike journeys since 2017. Behind the title, a map of London with the Thames, cycle routes in different colours and the busiest hire stations." width="100%">
  </a>
</p>

# London Cycling in Charts

[![Check](https://github.com/ShazMoghaddam/london-cycling-in-charts/actions/workflows/ci.yml/badge.svg)](https://github.com/ShazMoghaddam/london-cycling-in-charts/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
[![Report: live](https://img.shields.io/badge/report-live-0f7d57)](https://shazmoghaddam.github.io/london-cycling-in-charts/)

How London uses its hire bikes, told through 90+ million Santander Cycles journeys since 2017: the seasons, the weather, strikes and COVID, then forecasts of demand by station.

**[Read the report →](https://shazmoghaddam.github.io/london-cycling-in-charts/)** Nine chapters, 20+ charts and two maps, by day or by night. No cookies, no tracking, and every number checked against the data.

**Contents:** [What we found](#what-we-found) · [Data](#data) · [What the data can't tell us](#what-the-data-cant-tell-us) · [Run it](#run-it) · [How it fits together](#how-it-fits-together) · [Credits](#credits) · [Licence](#licence)

## What we found

| Chapter | In one line |
|---|---|
| [1. When the Tube stops](findings/01-when-the-tube-stops.md) | A strike across the whole Tube lifts hires by about 51%, and the effect is gone straight afterwards |
| [2. The map](findings/02-the-map.md) | Busy stations sit closer to cycle routes, but near the centre that's down to location, not the routes |
| [3. The sudden drop](findings/03-the-sudden-drop.md) | Hires fell about 30% the week prices and the hire system changed. Weather explains only about a tenth of the fall |
| [4. The year the rush hour vanished](findings/04-the-year-the-rush-hour-vanished.md) | COVID more than halved the 8am peak, then brought the busiest day in the data |
| [5. Rain and shine](findings/05-rain-and-shine.md) | Over 10 mm of rain costs about 40% of hires, and weekend riders mind it most |
| [6. The rise of the e-bike](findings/06-the-rise-of-the-e-bike.md) | E-bikes went from 5% to 19% of hires by adding bikes, not by each one being ridden more |
| [7. The shape of a year and a week](findings/07-the-shape-of-a-year-and-a-week.md) | June has twice the hires of December, but Christmas Day beats the days either side of it every year |
| [8. Can we predict tomorrow?](findings/08-can-we-predict-tomorrow.md) | For a whole day at 100 stations, our forecast misses by about 7%, against 16% for the same day last week. Chance sets a limit no model can beat |
| [9. How does London compare?](findings/09-how-does-london-compare.md) | 18% of central London's main roads have a cycle track beside them, against 46% in Paris, 75% in Amsterdam and 84% in Copenhagen |

Every number in the findings comes from the data when the pages are built. If new data stops supporting a sentence, the build fails.

## Data

Journeys come from [TfL's open data](https://cycling.data.tfl.gov.uk/), from 1 January 2017 to 31 May 2026. There are no missing days and no repeated journeys, and every full year is within 1.5% of TfL's published total. See [`data/COVERAGE.md`](data/COVERAGE.md) for the checks.

Two things made this harder than it looks:

- **The files changed.** TfL has used seven header layouts since 2017, and replaced its whole hire system in September 2022.
- **Station numbers get reused.** Number 371 was King Edward Walk in Waterloo and is now Brockwell Lido in Brixton. Stations are matched by name instead, with renames joined in a [reviewed table](data/manual/station_links.csv).

Around the hires, the project adds hourly weather, bank holidays, TfL's cycle routes, and a hand-made [list of Tube, rail and bus strikes](data/manual/strikes.csv) with a source for every day. Many announced strikes are called off, so only ones a source supports as having happened are used.

For the comparison, cycle tracks in four cities are measured from OpenStreetMap with one set of rules, because each city counts its own network differently.

The tables are described in [`data/README.md`](data/README.md).

## What the data can't tell us

- **How many bikes were docked.** The files show bikes leaving and arriving. Nobody can hire from an empty station, so real demand can be higher than hires.
- **Who is riding.** These are hires, not people.
- **All of London's cycling.** Privately owned bikes and other hire companies aren't included.

## Run it

You don't need the full download to use the summary tables or run the tests. To rebuild everything:

```bash
git clone https://github.com/ShazMoghaddam/london-cycling-in-charts.git
cd london-cycling-in-charts
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python data/fetch.py      # downloads about 13 GB, keeps about 1.5 GB
python findings/build.py  # redraws the charts and rewrites the findings
python report/build.py    # builds the report site
pytest
```

Training the forecasts takes several minutes, and is part of the first command. To run it alone, once you have the journeys: `python data/fetch.py --only forecasts`.

The city maps come from OpenStreetMap's free server, which is often busy. The step waits and tries again, and can be run alone with `python data/fetch.py --only cities`.

To see the site on your own computer, run `python -m http.server -d docs` and open http://localhost:8000. `python report/images.py` redraws the banner and the social preview, and needs Chrome or Chromium.

If the download stops, run it again and it carries on from the next file.

## How it fits together

<!-- bezel-diagram:start -->
<!-- Written by Bezel Diagram. Change bezel-diagram.yml instead of this part, or your edits will be lost. -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/diagram-dark.svg">
  <img src="assets/diagram-light.svg" alt="Diagram of how London Cycling in Charts fits together. 10 parts of the repo in 4 groups: Data pipeline, Findings, Website and Checks. Outside the repo: TfL open data, Open-Meteo and OpenStreetMap, Bezel Charts and Reader. The main path goes from TfL open data to Data refresh, then Summary tables, then Findings builder, then Nine chapters, then Site builder, then Report site, then Reader.">
</picture>

<details>
<summary><strong>About this diagram</strong></summary>

How London uses its hire bikes, told through 90+ million journeys since 2017.

**Repo:** [London Cycling in Charts](<https://github.com/ShazMoghaddam/london-cycling-in-charts>)<br>
**Built with:** Python, DuckDB, Bezel Charts<br>
**Made by:** Shaz Moghaddam<br>
**Last checked by a person:** 29 December 2026

**In words**

10 parts of the repo in 4 groups: Data pipeline, Findings, Website and Checks. Outside the repo: TfL open data, Open-Meteo and OpenStreetMap, Bezel Charts and Reader. The main path goes from TfL open data to Data refresh, then Summary tables, then Findings builder, then Nine chapters, then Site builder, then Report site, then Reader.

- **Data pipeline:** Data refresh (code that runs), Hand-made tables (stored data), Summary tables (stored data), Forecast model (code that runs)
- **Findings:** Findings builder (code that runs), Charts and maps (something to read), Nine chapters (something to read)
- **Website:** Site builder (code that runs), Report site (something to read)
- **Checks:** Tests (pass or fail check)

**Every arrow, with its proof** (the main path is in bold)

| From | What happens | To | Proof in the code |
|---|---|---|---|
| TfL open data | **gives every journey** | Data refresh | [<code>data/fetch.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/data/fetch.py)<br><code>raw = fetcher.download(file.url, RAW / file.name, file.size)</code> |
| Data refresh | **tidies and sums up** | Summary tables | [<code>data/fetch.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/data/fetch.py)<br><code>df.to&#95;csv(PROCESSED / name, index=False, lineterminator=&#34;&#92;n&#34;)</code> |
| Summary tables | **feed the findings** | Findings builder | [<code>cycling/findings/expected.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/cycling/findings/expected.py)<br><code>daily = pd.read&#95;csv(PROCESSED / &#34;daily.csv&#34;, parse&#95;dates=&#91;&#34;date&#34;&#93;)</code> |
| Findings builder | **writes, if claims hold** | Nine chapters | [<code>findings/build.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/findings/build.py)<br><code>(HERE / name).write&#95;text(page)</code> |
| Nine chapters | **give the words** | Site builder | [<code>cycling/site.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/cycling/site.py)<br><code>return (FINDINGS / f&#34;{self.stem}.md&#34;).read&#95;text(encoding=&#34;utf-8&#34;)</code> |
| Site builder | **builds every page** | Report site | [<code>cycling/site.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/cycling/site.py)<br><code>path.write&#95;text(text, encoding=&#34;utf-8&#34;)</code> |
| Report site | **read online** | Reader | [<code>README.md</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/README.md)<br><code>&#42;&#42;&#91;Read the report →&#93;(https&#58;//shazmoghaddam.github.io/london-cycling-in-charts/)&#42;&#42;</code> |
| Open-Meteo and OpenStreetMap | give weather and maps | Data refresh | [<code>cycling/cities.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/cycling/cities.py)<br><code>found = json.loads(fetcher.post&#95;text(OVERPASS&#95;URL, {&#34;data&#34;: query(CITY&#95;CENTRES&#91;city&#93;)}))</code> |
| Hand-made tables | add strikes, renames | Data refresh | [<code>cycling/context.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/cycling/context.py)<br><code>return pd.read&#95;csv(MANUAL / &#34;strikes.csv&#34;, keep&#95;default&#95;na=False)</code> |
| Data refresh | runs the test year | Forecast model | [<code>data/fetch.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/data/fetch.py)<br><code>forecast.backtest(con, pd.Timestamp(last&#95;summary&#95;day()), log)</code> |
| Forecast model | results saved in | Summary tables | [<code>data/fetch.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/data/fetch.py)<br><code>write(table.round(4), f&#34;{name}.csv&#34;)</code> |
| Findings builder | draws day and night | Charts and maps | [<code>findings/build.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/findings/build.py)<br><code>save(chart, draw)</code> |
| Bezel Charts | draws the charts | Findings builder | [<code>cycling/findings/seasons.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/cycling/findings/seasons.py)<br><code>return bc.matrix(</code> |
| Charts and maps | copied in | Site builder | [<code>cycling/site.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/cycling/site.py)<br><code>files&#91;DOCS / &#34;charts&#34; / chart&#93; = (CHARTS / chart).read&#95;text(encoding=&#34;utf-8&#34;)</code> |
| Tests | rebuild and compare | Nine chapters | [<code>tests/test&#95;findings.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/tests/test_findings.py)<br><code>assert (ROOT / &#34;findings&#34; / name).read&#95;text() == text</code> |
| Tests | check links, credits | Report site | [<code>tests/test&#95;site.py</code>](https://github.com/ShazMoghaddam/london-cycling-in-charts/blob/HEAD/tests/test_site.py)<br><code>def test&#95;credits&#95;the&#95;licences&#95;ask&#95;for&#95;are&#95;shown(html):</code> |

</details>
<!-- bezel-diagram:end -->

Drawn by [Bezel Diagram](https://github.com/ShazMoghaddam/bezel-diagram) from [`bezel-diagram.yml`](bezel-diagram.yml), with a line of code behind every arrow.

```
cycling/     pipeline code, and cycling/findings with one module per chapter
findings/    the findings, written by findings/build.py
docs/        the report site, written by report/build.py
report/      the site's build script, style sheet, fonts and images
charts/      every chart in light and dark, with its data beside it
data/        fetch script, source register, audit, summary tables, hand-made tables (data/manual)
tests/       offline checks on the code and the summary tables
```

## Credits

Charts by [Bezel Charts](https://github.com/ShazMoghaddam/bezel-charts). The site is set in [Overpass](https://github.com/RedHatOfficial/Overpass), under the SIL Open Font License.

Powered by TfL Open Data. Contains OS data © Crown copyright and database rights 2016 and Geomni UK Map data © and database rights [2019].

Parks: contains Ordnance Survey data © Crown copyright and database right 2026, under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). The Thames and some closed station locations come from the [spData](https://github.com/Nowosad/spData) package (CC0).

[Weather data by Open-Meteo.com](https://open-meteo.com/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), based on ERA5 from the Copernicus Climate Change Service. Times and rain hours were adjusted.

City maps: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), under the [Open Database Licence](https://opendatacommons.org/licenses/odbl/). Vélib’ trips: Ville de Paris, Bilan des déplacements 2025.

This is an independent project. It isn't affiliated with or endorsed by TfL or Santander.

## Licence

The code is under the [MIT licence](LICENSE). The data isn't: it keeps its own terms, mainly TfL's [Transport Data Service terms](https://tfl.gov.uk/corporate/terms-and-conditions/transport-data-service) CC BY 4.0 for the weather, and the Open Database Licence for `city_lanes.csv` and `city_maps.json`, so anything you make from those two tables and share must keep that licence. See [`data/sources.yaml`](data/sources.yaml).

---

Created by **Shaz Moghaddam** · London  
[Website](https://shazmoghaddam.github.io/) · [LinkedIn](https://www.linkedin.com/in/shazmoghaddam/)
