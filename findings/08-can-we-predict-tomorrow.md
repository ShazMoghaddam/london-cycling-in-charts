# 8. Can we predict tomorrow?

**Yes, usefully, but never perfectly.** For a whole day across 100 stations, our forecast misses by about 7%, against 16% if you just assume tomorrow will look like the same day last week. For one station in one hour, chance gets in the way, and no model can fix that.

## 8.1 Better than two simple guesses

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../charts/c8-accuracy-dark.svg">
  <img alt="Bar chart of the average miss for one station in one hour: same hour last week misses most, then the four-week average, then our model. The limit set by chance is lower still" src="../charts/c8-accuracy-light.svg">
</picture>

The model forecasts every hour of the next day at the 100 busiest stations. It was tested on 12 months it had never been trained on, June 2025 to May 2026.

| Average miss | One station, one hour | One station, whole day | All 100 stations, whole day |
|---|---:|---:|---:|
| Same hour last week | 1.86 bikes | 26% | 16% |
| Average of the last four weeks | 1.55 bikes | 22% | 14% |
| Our model | 1.38 bikes | 16% | 7% |

Over the year, it beats both simple methods at all 100 stations.

## 8.2 The limit set by chance

A typical hour at one of these stations sees only 2.7 hires. Suppose you knew for certain that a station averages three hires at this hour. Some days there would still be one, and some days five, just by chance.

We can estimate how big that effect is. If people turn up independently, even a perfect forecast would miss by about **1.1 bikes** an hour. Last week's figure misses by 1.86 and our model by 1.38. So the model closes about 64% of the gap between the simple guess and the best anyone could do.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../charts/c8-one-station-dark.svg">
  <img alt="Line chart of real and forecast hires in each hour of one week at the busiest station. The forecast follows the daily shape, while real hires jump around it" src="../charts/c8-one-station-light.svg">
</picture>

This is an ordinary week at Hyde Park Corner, picked by a fixed rule and not because it went well. The forecast gets the shape of each day, while real hires jump around it.

## 8.3 It earns its keep on unusual days

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../charts/c8-kinds-of-day-dark.svg">
  <img alt="Bar chart comparing the average miss of the four-week average and our model on weekdays, weekends, dry days, very wet days, bank holidays and whole-Tube strikes" src="../charts/c8-kinds-of-day-light.svg">
</picture>

On an ordinary weekday, the average of the last four weeks is already a decent guess, and the model improves on it by 10%. On the 8 bank holidays it improves on it by 41%, and on the 28 very wet days by 21%.

Tube strikes are the exception, at 4%. The model had seen very few before the test year, so it had little to learn from.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../charts/c8-winter-dark.svg">
  <img alt="Line chart of hires a day through winter 2025 to 2026. Our model follows the fall before Christmas and the return in January but misses a jump on Christmas Day; last week's figure lags a week behind" src="../charts/c8-winter-light.svg">
</picture>

Winter shows its strength and its weakness. Last week's figure is always a week late, while the model expects the fall before Christmas and the return in January.

But it badly missed **Christmas Day**: 4,734 hires, against a forecast of 1,726. Hire bikes are always busy that day (see [chapter 7](07-the-shape-of-a-year-and-a-week.md)), but the model was only told that it was near Christmas, not which day it was. We found this after the test, so we've left the score as it is. Fixing it now and quoting a better score would be marking our own homework.

## 8.4 Could it help plan the vans?

A little. Bikes pile up at some stations and drain from others, so vans move them around. For each weekday morning, we asked each method to name the 10 stations that would lose the most bikes between 7am and 10am. The model got 7.6 right on average, against 7.4 for the four-week average and 7.0 for last week's figure.

That's only a small gain, because it's mostly the same stations every morning.

## How it works

The model is gradient boosting: hundreds of small decision trees, each correcting the mistakes of the ones before. It sees recent hires at each station, the hour, the day, holidays, Tube strikes and the weather.

- **No peeking.** A forecast only uses hires up to the day before. The stations and settings were chosen on the year before the test year.
- **It starts in October 2022,** because demand was different before the changes in chapter 3.

## What this can't tell us

- **The weather was real, not forecast.** A live system would use a weather forecast, which is sometimes wrong. For one station in one hour that hardly matters: with no weather at all, the average miss only rises from 1.38 to 1.41. But for a whole day across all 100 stations it goes from 7% to 11%, because the weather moves every station the same way. That still beats both simple methods. A real forecast should land somewhere in between.
- **It predicts hires, not demand.** Nobody can hire from an empty station, so a forecast of few hires could mean few riders or no bikes.
- **It doesn't know how many bikes are docked,** which real van planning would need.
- **The limit set by chance is an estimate.** People arriving in groups would raise it, and it uses the model's own forecasts as the true averages.
- Days when a station was closed all day aren't scored, and neither is 5 August 2025, when the whole scheme was down.
