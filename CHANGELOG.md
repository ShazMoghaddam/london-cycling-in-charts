# Changelog

All notable changes to this project are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [semantic versioning](https://semver.org/).

## [Unreleased]

### Added
- A diagram of how the repo fits together, drawn by Bezel Diagram with a line of code behind every arrow. A workflow redraws it when its YAML file changes, and comments when it may be out of date.

## [1.0.0] - 2026-12-29

### Added
- The report site in `docs/`: a home page that opens on the map, a page for each chapter, and a page for sources, licences and privacy. It follows the reader's light or dark setting, works with a keyboard and on a phone, uses no scripts, cookies or tracking, and loads nothing from other websites.
- A bike that climbs the footer as you scroll. It stays still if you've turned motion off.
- README banner and social preview, drawn from the project's own map (`python report/images.py`).
- Tests that the site matches the findings, its links work, every image is described and the credits the licences ask for are shown.
- Chapter 9, "How does London compare?": cycle tracks, joined-up networks, trips by bike and hire bikes in London, Paris, Amsterdam and Copenhagen, with a map of all four at the same scale.
- One measure of cycle tracks for four cities from OpenStreetMap (`python data/fetch.py --only cities`), within 5 km of each centre. It handles tracks drawn as their own line and tracks only noted on the road.
- Yearly and monthly Vélib’ trips, and the share of trips by bike in each city, with sources.
- Forecasts: next-day hires and arrivals for every hour at the 100 busiest stations, tested on 12 months the model never trained on, against two simple methods and an estimate of the limit set by chance.
- A Christmas Day section in chapter 7: with no other public transport running, it beats Christmas Eve and Boxing Day every year.
- Chapter 8, "Can we predict tomorrow?", with the results, the limits and how the test was kept fair.
- Findings: seven chapters on Tube strikes, the map, the September 2022 drop, COVID, weather, e-bikes and seasons. Each says what the data can't tell us, and the build fails if the data stops supporting its text.
- A model of expected hires from season, weekday and weather, so strikes are compared with a normal day that had the same weather.
- A map of TfL's cycle routes, parks, the Thames and every station, drawn without outside map services.
- Charts in a printed-map style, in light and dark, drawn with Bezel Charts. A workflow redraws them when a new version comes out.
- `bikes_monthly.csv`: hires, bikes used and trip length by bike type.
- Data pipeline (`python data/fetch.py`): every Santander Cycles journey from January 2017 to May 2026, downloaded from TfL one file at a time, converted to Parquet and then deleted, so 13 GB of downloads becomes about 1.5 GB. It carries on where it stopped if interrupted.
  - Reads all seven header layouts TfL has used, plus one Excel file, and stops on a layout it doesn't know.
  - Puts back leading zeros missing from station numbers in four 2024 files.
- One identity for each station across TfL's two hire systems, matched by name because TfL reuses station numbers. Out-of-date names in late 2020 are corrected, and renames are joined in a reviewed table (`data/manual/station_links.csv`), each with a reason and checked by distance where an old location is known.
- Summary tables in `data/processed/`: hires by day and by hour, hires and arrivals by station and month, and a station table with locations.
- Data audit (`data/COVERAGE.md`): missing days, repeated journeys, outages and a comparison with TfL's published yearly totals. The run fails if a check does.
- Source register (`data/sources.yaml`) with the provider, licence and caveats for every table.
- Offline tests and a Check workflow (lint and tests).
- Context for the hires: hourly weather from Open-Meteo (ERA5), bank holidays, TfL's open cycle routes, and a hand-made table of Tube, rail and bus strikes since 2017 with a source for every day.
- Locations for 30+ closed stations, so about 99.9% of hires can be mapped. Stations that leave TfL's live feed keep their last known location.
- Repo standards: security policy, contribution guide, Dependabot.

[Unreleased]: https://github.com/ShazMoghaddam/london-cycling-in-charts/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/ShazMoghaddam/london-cycling-in-charts/releases/tag/v1.0.0
