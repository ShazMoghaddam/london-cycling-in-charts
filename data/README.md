# Data

Run `python data/fetch.py` from the repo root to rebuild everything here. Sources, licences and caveats are in [`sources.yaml`](sources.yaml), and the latest checks are in [`COVERAGE.md`](COVERAGE.md).

## Summary tables (`processed/`)

| File | One row per | Columns |
|---|---|---|
| `daily.csv` | day | `date`, `hires`, `ebike_hires` (blank before 12 September 2022), `median_minutes` |
| `hourly.csv` | hour with at least one hire | `hour` (London time), `hires` |
| `station_monthly.csv` | station and month | `station_id`, `month`, `hires`, `arrivals` |
| `bikes_monthly.csv` | bike type and month | `month`, `bike_type`, `hires`, `bikes_used`, `median_minutes` |
| `stations.csv` | public station | see below |
| `weather_hourly.csv` | hour | `hour` (London time), `hour_utc`, `temperature_c`, `rain_mm`, `snow_cm`, `wind_kmh` |
| `calendar.csv` | day | `date`, `bank_holiday`, `tube_strike`, `rail_strike`, `bus_strike` (`network`, `part` or blank), `scheme_down` |
| `cycle_routes.geojson` | open cycle route | `label`, `name`, `programme` |

| `city_lanes.csv` | city | km of `track`, painted `lane`, path `shared` with walkers and `bus_lane` within 5 km of the centre, `main_road_km`, the share of main roads with a track, and the share of track in the largest joined-up piece |
| `city_maps.json` | city | the lines drawn on the four-city map, in whole metres east and north of the centre |

The forecast tables (`forecast_*.csv`) hold the results of the test in [chapter 8](../findings/08-can-we-predict-tomorrow.md). Errors are the average miss in bikes, unless the column ends in `_pct`. The methods are `last_week`, `four_weeks`, `model` and `model_without_weather`.

| File | One row per |
|---|---|
| `forecast_summary.csv` | method |
| `forecast_situations.csv` | kind of day, such as very wet days |
| `forecast_stations.csv` | station |
| `forecast_days.csv` | day, for all 100 stations together |
| `forecast_morning.csv` | weekday morning: how many of the 10 stations that lost the most bikes each method named |
| `forecast_example.csv` | hour, for one week at the busiest station |
| `forecast_settings.csv` | model settings tried |

`stations.csv` has:

- `station_id`: a readable key made from the name, used in every table.
- `name`, `area`: the latest name, and the area after the last comma.
- `in_use`: had a hire in the last four weeks of the data.
- `old_number`, `new_number`: TfL's numbers before and after September 2022, from the live feed.
- `lat`, `lon`, `docks`: from the live feed, or the last known value once a station leaves it.
- `location_source`: where the location came from. Blank if it isn't known.
- `first_hire`, `last_hire`, `hires`, `arrivals`: activity since January 2017.

## Hand-made tables (`manual/`)

- `station_links.csv`: station names that mean the same place, with the reason. `number` is only filled in when the name alone would be ambiguous.
- `not_public.csv`: workshops, event docks and test entries. Their hires count in the London totals but not as stations.
- `station_locations.csv`: locations of closed stations the live feed never listed.
- `parks.geojson`, `thames.geojson`: park and river outlines for the map.
- `strikes.csv`: one row per strike day and dispute. `outcome` is `confirmed` when a source supports that it happened, and `announced` when we only know it was planned. Only confirmed ones reach `calendar.csv`.
- `cycling_share.csv`: share of trips by bike in each city. `counts` says which trips, as every city counts differently.
- `velib_trips.csv`: Vélib’ trips in Paris by year, and by month for 2024 and 2025. Yearly rows have no month.
- `official_annual_hires.csv`: TfL's published totals, used only to check ours.

## Local files (`local/`, not in Git)

- `journeys/*.parquet`: every journey, one file per TfL file.
- `cities/*.json.gz`: streets and cycle tracks around each city centre, as downloaded from OpenStreetMap. Delete them to get newer maps.
- `station_hourly.parquet`: hires and arrivals by station and hour, for the forecasts.

To query every journey:

```python
import duckdb

duckdb.sql("select count(*) from 'data/local/journeys/*.parquet'")
```
