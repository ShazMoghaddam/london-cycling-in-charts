# Data

Run `python data/fetch.py` from the repo root to rebuild everything here. Sources, licences and caveats are in [`sources.yaml`](sources.yaml), and the latest checks are in [`COVERAGE.md`](COVERAGE.md).

## Summary tables (`processed/`)

| File | One row per | Columns |
|---|---|---|
| `daily.csv` | day | `date`, `hires`, `ebike_hires` (blank before 12 September 2022), `median_minutes` |
| `hourly.csv` | hour with at least one hire | `hour` (London time), `hires` |
| `station_monthly.csv` | station and month | `station_id`, `month`, `hires`, `arrivals` |
| `stations.csv` | public station | see below |

`stations.csv` has:

- `station_id`: a readable key made from the name, used in every table.
- `name`, `area`: the latest name, and the area after the last comma.
- `in_use`: had a hire in the last four weeks of the data.
- `old_number`, `new_number`: TfL's numbers before and after September 2022, from the live feed.
- `lat`, `lon`, `docks`: from the live feed, so blank for stations no longer in it.
- `first_hire`, `last_hire`, `hires`, `arrivals`: activity since January 2017.

## Hand-made tables (`manual/`)

- `station_links.csv`: station names that mean the same place, with the reason. `number` is only filled in when the name alone would be ambiguous.
- `not_public.csv`: workshops, event docks and test entries. Their hires count in the London totals but not as stations.
- `official_annual_hires.csv`: TfL's published totals, used only to check ours.

## Local files (`local/`, not in Git)

- `journeys/*.parquet`: every journey, one file per TfL file.
- `station_hourly.parquet`: hires and arrivals by station and hour, for the forecasts.

To query every journey:

```python
import duckdb

duckdb.sql("select count(*) from 'data/local/journeys/*.parquet'")
```
