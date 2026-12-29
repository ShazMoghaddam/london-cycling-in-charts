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

**Contents:** [What we found](#what-we-found) · [Data](#data) · [What the data can't tell us](#what-the-data-cant-tell-us) · [Run it](#run-it) · [Layout](#layout) · [Credits](#credits) · [Licence](#licence)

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

## Layout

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
