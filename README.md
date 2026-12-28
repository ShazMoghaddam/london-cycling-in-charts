# London Cycling in Charts

[![Check](https://github.com/ShazMoghaddam/london-cycling-in-charts/actions/workflows/ci.yml/badge.svg)](https://github.com/ShazMoghaddam/london-cycling-in-charts/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)

How London uses its hire bikes, told through 90+ million Santander Cycles journeys since 2017: the seasons, the weather, strikes and COVID, then forecasts of demand by station.

**Status:** in progress. The journeys, weather, strikes and cycle routes are ready. Findings, forecasts and the report site come next.

**Contents:** [Plan](#plan) · [Data](#data) · [What the data can't tell us](#what-the-data-cant-tell-us) · [Run it](#run-it) · [Layout](#layout) · [Credits](#credits) · [Licence](#licence)

## Plan

1. **Data pipeline** (done): every journey since 2017 in one tidy, checked format.
2. **Context** (done): weather, strikes, bank holidays and TfL's cycle routes.
3. **Findings:** seasons, COVID, the 2023 drop, rain, strikes, e-bikes, and a map of routes and busy stations.
4. **Forecasts:** hourly demand at the 100 busiest stations, tested against a simple baseline.
5. **City comparison:** London beside Amsterdam, Copenhagen and Paris.
6. **Report site.**

## Data

Journeys come from [TfL's open data](https://cycling.data.tfl.gov.uk/), from 1 January 2017 to 31 May 2026. There are no missing days and no repeated journeys, and every full year is within 1.5% of TfL's published total. See [`data/COVERAGE.md`](data/COVERAGE.md) for the checks.

Two things made this harder than it looks:

- **The files changed.** TfL has used seven header layouts since 2017, and replaced its whole hire system in September 2022.
- **Station numbers get reused.** Number 371 was King Edward Walk in Waterloo and is now Brockwell Lido in Brixton. Stations are matched by name instead, with renames joined in a [reviewed table](data/manual/station_links.csv).

Around the hires, the project adds hourly weather, bank holidays, TfL's cycle routes, and a hand-made [list of Tube, rail and bus strikes](data/manual/strikes.csv) with a source for every day. Many announced strikes are called off, so only ones a source supports as having happened are used.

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
pytest
```

If the download stops, run it again and it carries on from the next file.

## Layout

```
cycling/     pipeline code: downloader, file list, journey reader, stations, summaries, context, audit
data/        fetch script, source register, audit, summary tables, hand-made tables (data/manual)
tests/       offline checks on the code and the summary tables
```

## Credits

Powered by TfL Open Data. Contains OS data © Crown copyright and database rights 2016 and Geomni UK Map data © and database rights [2019].

Station locations for some closed stations come from the [spData](https://github.com/Nowosad/spData) package (CC0).

[Weather data by Open-Meteo.com](https://open-meteo.com/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), based on ERA5 from the Copernicus Climate Change Service. Times and rain hours were adjusted.

This is an independent project. It isn't affiliated with or endorsed by TfL or Santander.

## Licence

The code is under the [MIT licence](LICENSE). The data isn't: it keeps its own terms, mainly TfL's [Transport Data Service terms](https://tfl.gov.uk/corporate/terms-and-conditions/transport-data-service) and CC BY 4.0 for the weather. See [`data/sources.yaml`](data/sources.yaml).

---

Created by **Shaz Moghaddam** · London  
[Website](https://shazmoghaddam.github.io/) · [LinkedIn](https://www.linkedin.com/in/shazmoghaddam/)
