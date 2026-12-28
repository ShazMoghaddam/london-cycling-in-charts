# Changelog

All notable changes to this project are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [semantic versioning](https://semver.org/).

## [Unreleased]

### Added
- Data pipeline (`python data/fetch.py`): every Santander Cycles journey from January 2017 to May 2026, downloaded from TfL one file at a time, converted to Parquet and then deleted, so 13 GB of downloads becomes about 1.5 GB. It carries on where it stopped if interrupted.
  - Reads all seven header layouts TfL has used, plus one Excel file, and stops on a layout it doesn't know.
  - Puts back leading zeros missing from station numbers in four 2024 files.
- One identity for each station across TfL's two hire systems, matched by name because TfL reuses station numbers. Out-of-date names in late 2020 are corrected, and renames are joined in a reviewed table (`data/manual/station_links.csv`), each with a reason.
- Summary tables in `data/processed/`: hires by day and by hour, hires and arrivals by station and month, and a station table with locations.
- Data audit (`data/COVERAGE.md`): missing days, repeated journeys, outages and a comparison with TfL's published yearly totals. The run fails if a check does.
- Source register (`data/sources.yaml`) with the provider, licence and caveats for every table.
- Offline tests and a Check workflow (lint and tests).
- Repo standards: security policy, contribution guide, Dependabot.
