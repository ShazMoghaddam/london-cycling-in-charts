"""The words of the findings, with every number taken from the results.

Each page starts by checking the claims its text makes. If new data stops supporting one, the build
fails with that claim, so the words can't quietly become wrong.
"""

from __future__ import annotations

from ..theme import picture
from . import compare, covid, drop, ebikes, seasons, strikes, tomorrow, weather
from .city_map import ALT as MAP_ALT
from .city_map import NEAR


class ClaimError(RuntimeError):
    """The text says something the data no longer supports."""


def check(**claims: bool) -> None:
    broken = [name.replace("_", " ") for name, true in claims.items() if not true]
    if broken:
        raise ClaimError("the data does not support: " + "; ".join(broken))


def near(value: float, target: float, within: float) -> bool:
    return abs(value - target) <= within


def strikes_page(f: dict) -> str:
    kinds = f["kinds"].set_index("strike")
    whole, drivers, rail = (
        kinds.loc[k] for k in ("Whole Tube", "Tube drivers, part of the day", "National rail")
    )
    each, hours = f["each"], f["hours"]["extra_pct"]
    top = each["extra_pct"].idxmax()
    check(
        a_tube_strike_clearly_lifts_hires=whole.low_pct > 20,
        only_tube_strikes_are_clear=set(kinds.index[kinds["clear"]])
        == {"Whole Tube", "Tube drivers, part of the day"},
        every_strike_day_was_above_normal=(each["extra_pct"] > 0).all(),
        seven_rises_more_than_eight=hours[7] > hours[8] + 10,
        extra_hires_all_day=(hours.loc[6:22] > 30).all(),
        rail_range_ends_at_zero=near(rail.high_pct, 0, 0.5),
        no_lasting_effect=abs(f["after_pct"]) < 4,
    )
    return f"""# 1. When the Tube stops

**A strike across the whole Tube lifts bike hires by about {whole.effect_pct:.0f}%.** Extra rides come all day, and hires go back to normal straight afterwards.

## 1.1 Every whole-Tube strike day brought more hires than normal

{picture("c1-each-strike", "Bar chart of extra hires on each Tube strike day, from 7% on 6 June 2022 to 93% on 15 March 2023")}

Across the {whole.days:.0f} full strike days from 2017 to 2025, hires were {whole.effect_pct:.0f}% above what we'd expect for the season, weekday and weather (likely range {whole.low_pct:.0f}% to {whole.high_pct:.0f}%). The biggest was {strikes.label(top)}, at {each["extra_pct"].max():.0f}%. In April 2026 only drivers struck, from noon to noon, and many trains ran. The rise was smaller, at {drivers.effect_pct:.0f}%.

**Why allow for weather?** On 10 September 2025 it rained {each.loc["2025-09-10", "rain_mm"]:.0f} mm in the daytime. A plain comparison with other weeks would have made that strike look much weaker than it was.

## 1.2 The extra rides come all day

{picture("c1-through-the-day", "Line chart of hires by hour on Tube strike days and on the same weekdays without a strike. Strike days are higher from 5am to midnight")}

Hires rose by a third or more in every hour from 6am to 10pm. But the 8am peak rose {hours[8]:.0f}%, less than 7am ({hours[7]:.0f}%) or 4pm ({hours[16]:.0f}%). One possible reason is that docks near stations ran out of bikes at the busiest time. The data shows bikes leaving, not how many were left, so it can't prove that.

## 1.3 Other strikes have no clear effect

{picture("c1-kinds-of-strike", "Bar chart of the average change in hires by kind of strike. Whole-Tube strikes and Tube driver strikes are clear rises; the others are marked unclear")}

National rail strikes look {abs(rail.effect_pct):.0f}% lower, but the likely range ({abs(rail.low_pct):.0f}% lower to no change at all) includes zero, so we can't call it. The same goes for strikes on some Tube lines, at some rail companies and at some bus companies.

## 1.4 The effect doesn't last

In the two weeks after a strike, hires averaged {f["after_pct"]:.0f}% above expected, which is well within normal ups and downs. On this evidence, strikes don't turn Tube passengers into regular hirers.

## How sure are we?

- Single days are noisy. An ordinary weekday can easily be 30% away from what the model expects, so trust the averages more than any one bar.
- The ranges come from moving the same pattern of days to every other week in the data and seeing how far the average strays by chance.
- Only strikes that a source supports as having happened are counted. The bus list isn't complete.
- South Western Railway's month-long strike in December 2019 is left out, as it leaves almost no normal days to compare with.
"""


def map_page(f: dict) -> str:
    zones = f["zones"].set_index("from_centre")
    inner = zones["difference_pct"].iloc[:2]
    outer = zones["difference_pct"].iloc[2:]
    check(
        busiest_are_closer=f["top_distance"] < 0.6 * f["rest_distance"],
        no_gap_near_the_centre=inner.abs().max() < 8,
        a_gap_further_out=outer.min() > 15,
    )
    rows = "\n".join(
        f"| {name} | {z.near_hires:,.0f} | {z.far_hires:,.0f} | {z.difference_pct:+.0f}% |"
        for name, z in zones.iterrows()
    )
    return f"""# 2. The map

**The busiest stations sit closer to cycle routes. But near the centre of London, that turns out to be about where they are, not the routes.**

{picture("c2-map", MAP_ALT)}

The {int(f["stations"]["busiest"].sum())} busiest stations made {f["top_share"]:.0%} of hires in the latest 12 months. They cluster in three places: around Hyde Park, near the big rail stations, and in the City.

## 2.1 Are busy stations closer to cycle routes?

Yes. The typical busy station is {f["top_distance"]:.0f} metres from a route, and the typical other station is {f["rest_distance"]:.0f} metres away.

But routes and busy stations are both concentrated in the middle of London, so that comparison isn't fair. This table compares stations at a similar distance from Charing Cross:

| Distance from the centre | Typical hires a year, within {NEAR} m of a route | Further from a route | Difference |
|---|---:|---:|---:|
{rows}

Within 3.5 km of the centre, being near a route makes almost no difference. Further out, stations near a route are over 20% busier.

## What this can't tell us

- **It's a link, not a cause.** Outside the centre, TfL may have built routes where people already cycled.
- Distances are in a straight line. A route on the far side of the river or a railway may be further in practice.
- The routes file has no opening dates, so it can't show what happened when a route opened.
"""


def drop_page(f: dict) -> str:
    split = f["split"]
    fall = split["after"] - split["before"]
    share = split["weather"] / fall
    falls = f["aug_oct"]
    check(
        weekends_fell_more=f["weekend_pct"] < f["weekday_pct"] - 10,
        weather_is_a_small_part=0.03 < share < 0.2,
        biggest_autumn_fall=min(falls, key=falls.get) == 2022,
        overnight_drop=near(f["week_after"] / f["week_before"], 0.7, 0.03),
    )
    return f"""# 3. The sudden drop

**Hires fell by about 30% in September 2022, almost overnight, and have never fully recovered.** It happened the week TfL changed its prices and its hire system. Weekend hires fell the most.

## 3.1 It began in one week

{picture("c3-by-month", "Line chart of average hires a day by month from 2017 to 2026, with a step down in September 2022 when prices and the hire system changed")}

In the week to 4 September 2022 there were {f["week_before"]:,.0f} hires a day. In the week to 18 September there were {f["week_after"]:,.0f}. Hires often dip after summer, but from August to October 2022 they fell {abs(falls[2022]):.0%}, the biggest autumn fall in the data.

The scheme closed on the evening of 9 September and reopened on 12 September with:

- **A new price for casual riders:** £1.65 for each ride of up to 30 minutes. Before, £2 bought a whole day of short rides.
- **A dearer annual membership:** £120, up from £90.
- **A new hire system,** with the first e-bikes following in October.

([TfL's announcement](https://tfl-newsroom.prgloo.com/news/tfl-press-release-santander-cycles-to-launch-e-bikes-in-london-from-september))

## 3.2 Weekends fell most

{picture("c3-by-hour", "Line chart of the change in hires by hour between summer 2022 and summer 2023. Weekends fell about 50% from midday on; weekday rush hours fell least, around 20%")}

From summer 2022 to summer 2023, weekend hires fell {abs(f["weekend_pct"]):.0f}% and weekday hires {abs(f["weekday_pct"]):.0f}%. Commuting hours held up best. That pattern fits the price change: a day of several short leisure rides went from £2 to £1.65 for each one, while members' rides stayed unlimited.

TfL reached a similar view. [Its 2024 board paper](https://board.tfl.gov.uk/documents/s22633/csopp20240710-Part1-item07-Santander-Cycles-customer-hires.pdf) says the new single-ride price reduced casual hires, which fell from 4.4 million in 2022/23 to 1.7 million in 2023/24. It also points to competition from dockless e-bikes. A day pass came back in March 2024.

## 3.3 The weather was only a small part

{picture("c3-weather", "Waterfall chart from January to July 2022 to the same months of 2023. Worse weather explains a small part of the fall and everything else explains most of it")}

In 2023, [TfL said bad weather had a significant impact](https://road.cc/content/news/bad-weather-blamed-boris-bike-hires-fall-303353) on casual hires. Comparing January to July of both years, hires fell by {abs(fall) / 1e6:.1f} million. If 2023 had had 2022's weather, about {abs(split["weather"]) / 1e6:.1f} million of those would have stayed. So weather explains roughly {share:.0%} of the fall.

## What this can't tell us

- **Which change mattered most.** The price, the membership fee and the system all changed on the same day, and dockless rivals were growing at the time. The timing points to that week's changes, but can't separate them.
- Whether people stopped cycling, or moved to their own bikes or to rivals like Lime. Neither is in this data.
"""


def covid_page(f: dict) -> str:
    share, weekend = f["clock_share"], f["weekend_share"]
    check(
        rush_hour_halved=share.loc[2020, 8] < 0.5 * share.loc[2019, 8],
        rush_hour_not_fully_back=share.loc[2025, 8] < share.loc[2019, 8] - 1,
        weekends_back_to_normal=near(weekend[2025], weekend[2019], 1),
        record_day_in_lockdown=str(f["record_day"].date()) == "2020-05-30",
        most_record_days_were_2020=f["top_ten_2020"] > 5,
        trips_longer_in_2020=f["minutes"][2020] >= f["minutes"][2019] + 2,
    )
    return f"""# 4. The year the rush hour vanished

**COVID emptied the morning commute and filled the sunny afternoons.** The busiest day London's hire bikes have had since 2017 came during lockdown.

## 4.1 First a collapse, then a record

{picture("c4-weeks", "Line chart of average hires a day by week in 2020 and 2019. 2020 falls sharply at the first lockdown, then passes 2019 from May")}

In the first four weeks after lockdown began on 23 March 2020, hires were {abs(f["first_weeks_pct"]):.0f}% below the same weeks of 2019. Then they soared. From May to August they were {f["summer_pct"]:.0f}% above 2019, and **30 May 2020 is the busiest day in this data, with {f["record"]:,} hires**. {f["top_ten_2020"]} of the 10 busiest days since 2017 were in 2020.

## 4.2 The 8am rush more than halved

{picture("c4-clock", "Grid of the share of weekday hires in each hour by year. In 2019, 13.5% were at 8am; in 2020 after lockdown began, 5.9%; by 2025, 11.8%")}

In 2019, {share.loc[2019, 8]:.1f}% of weekday hires began between 8am and 9am. In 2020, after lockdown began, it was {share.loc[2020, 8]:.1f}%. The rush has mostly returned, to {share.loc[2025, 8]:.1f}% in 2025, but it's still flatter than before.

Weekends went the other way, from {weekend[2019]:.0f}% of hires in 2019 to {weekend[2020]:.0f}% after lockdown began, and are now back to {weekend[2025]:.0f}%. The typical trip grew from {f["minutes"][2019]:.0f} minutes to {f["minutes"][2020]:.0f} across 2020, then returned to {f["minutes"][2025]:.0f}.

## What this can't tell us

- Why people rode. Fewer commutes, longer trips and busier weekends fit riding for leisure and exercise, but the data doesn't record a purpose.
- How much was COVID alone. May 2020 was also very sunny.
- The flatter rush hour since 2022 may come from home working, but the price change in chapter 3 affects those years too.
"""


def weather_page(f: dict) -> str:
    rain, warm, ten = f["rain"], f["temperature"], f["ten_degrees"]
    light, heavy = rain.index[0], rain.index[-1]
    check(
        more_rain_fewer_hires=rain["all"].is_monotonic_decreasing,
        weekends_mind_rain_more=(rain["weekend"] < rain["weekday"]).all(),
        warmer_is_busier=warm.is_monotonic_increasing,
        warmth_fades=(warm[30] - warm[20]) < 0.7 * (warm[20] - warm[10]),
        weekends_love_warmth_more=ten["weekend"] > ten["weekday"] + 5,
    )
    return f"""# 5. Rain and shine

**A very wet day costs the scheme about {abs(rain.loc[heavy, "all"]):.0f}% of its hires.** Weekend riders are the most easily put off, and the most easily tempted by the sun.

## 5.1 The more it rains, the fewer people ride

{picture("c5-rain", "Bar chart of the change in hires by amount of daytime rain, for weekdays and weekends. Falls deepen from about 5% to 35% on weekdays and from 9% to 46% at weekends")}

Even a little rain matters: {light} between 7am and 10pm cuts hires by {abs(rain.loc[light, "all"]):.0f}%. With over 10 mm it's {abs(rain.loc[heavy, "weekday"]):.0f}% on weekdays and {abs(rain.loc[heavy, "weekend"]):.0f}% at weekends. Commuters may have less choice about when to travel.

## 5.2 Warmth helps, but less and less

{picture("c5-temperature", "Line chart of the change in hires by daytime temperature compared with 10 degrees, rising steadily and then flattening above about 25 degrees")}

Going from 10°C to 20°C goes with {warm[20]:.0f}% more hires. The next ten degrees add much less. At weekends that first step is worth {ten["weekend"]:.0f}%, against {ten["weekday"]:.0f}% on weekdays. An extra 10 km/h of wind goes with {abs(f["wind_pct"]):.0f}% fewer.

## How sure are we?

- These compare days in the same month, so they show the effect of a warm or wet day, not of summer or winter.
- Rain is measured over an area about 25 km wide, so a local shower can be missed. That probably makes the real effect of rain a little stronger than shown.
- There were only {f["very_hot_days"]} days that averaged 28°C or more, so the hot end of the curve is a rough guide. It doesn't show whether extreme heat puts people off.
"""


def ebikes_page(f: dict) -> str:
    share, bikes, per_bike = f["share"], f["bikes"], f["per_bike"]
    first, last = slice("2023-05", "2024-04"), slice("2025-05", "2026-04")
    early, late = per_bike["ebike"].loc[first].mean(), per_bike["ebike"].loc[last].mean()
    check(
        fleet_about_four_times=near(bikes.iloc[-1] / bikes.loc["2024-05"], 4, 0.5),
        each_ebike_hired_less=late < 0.8 * early,
        ebikes_growing=f["ebike_change_pct"] > 10,
        classic_slipping=-10 < f["classic_change_pct"] < 0,
        ebikes_still_busier_each=f["per_bike_year"]["ebike"] > f["per_bike_year"]["classic"],
    )
    return f"""# 6. The rise of the e-bike

**E-bikes went from {share.iloc[0]:.0f}% of hires to {share.iloc[-1]:.0f}% in under four years.** Nearly all of that came from adding more of them, not from each one being ridden more.

## 6.1 More bikes, more hires

{picture("c6-fleet-and-share", "Bars of e-bikes used each month, rising in steps from about 500 to over 2,100, with a line for their share of hires rising from 5% to 19%")}

About {round(bikes.loc["2024-05"], -1):,} e-bikes were in use in May 2024, and {round(bikes.iloc[-1], -1):,} two years later. Their share of hires climbed each time more arrived.

But each e-bike is hired less often than when they were scarce: {early:.1f} times a day in the year to April 2024, and {late:.1f} in the year to April 2026. That's now close to a classic bike, at {f["per_bike_year"]["classic"]:.1f}.

## 6.2 Are they replacing classic bikes?

{picture("c6-by-type", "Stacked area chart of hires each month by type of bike. Classic bikes make up most hires, with a growing band of e-bikes on top")}

A little, perhaps. In the latest 12 months, e-bike hires rose {f["ebike_change_pct"]:.0f}% and classic hires fell {abs(f["classic_change_pct"]):.0f}%, so the total still grew. E-bike trips are longer, typically {f["minutes"]["ebike"]:.0f} minutes against {f["minutes"]["classic"]:.0f}.

## What this can't tell us

- Whether e-bike riders are new, or switched from classic bikes. The data has no rider details, which is right for privacy.
- What would happen with even more e-bikes. Hires per bike have fallen as the fleet grew, so the next thousand may add less than the last.
- The number of e-bikes counts those hired at least once in a month, so any that were never hired are missed.
"""


def seasons_page(f: dict) -> str:
    index, week, grid = f["index"], f["week"], f["grid"]
    peak = week.stack().idxmax()
    xmas, minutes = f["christmas"], f["christmas_minutes"]
    ratio = index.max() / index[12]
    check(
        june_or_july_is_busiest=index.idxmax() in (6, 7),
        december_is_quietest=index.idxmin() == 12,
        about_twice=near(ratio, 2, 0.15),
        tuesday_at_eight=peak == (1, 8),
        christmas_day_always_beats_its_neighbours=(
            f["christmas"]["25"] > f["christmas"][["24", "26"]].max(axis=1)
        ).all(),
        christmas_trips_are_longer=minutes.iloc[1] > 1.8 * minutes.iloc[0],
        monday_and_friday_quieter=week.loc[[0, 4], 8].max() < week.loc[[1, 2, 3], 8].min(),
    )
    drop_friday = 100 * (1 - week.loc[4, 8] / week.loc[1, 8])
    return f"""# 7. The shape of a year and a week

**June has about twice as many hires as December, and 8am on a Tuesday is the busiest hour of the week.**

## 7.1 The year

{picture("c7-years", "Grid of average hires a day by month and year. Summer months are busiest and December quietest, and every month from September 2022 is quieter than the summer before")}

In a typical year, {seasons.MONTHS[index.idxmax() - 1]} is {index.max() - 100:.0f}% above the average month and December {100 - index[12]:.0f}% below it. You can read the other chapters in this grid too: the dip in March and April 2020, the lockdown summer that followed, and the quieter months from September 2022. The busiest month of all was June 2022, with {grid.loc[2022, 6]:,.0f} hires a day.

## 7.2 The week

{picture("c7-week", "Grid of average hires by hour and day of the week. Weekday peaks at 8am and 5pm to 6pm are strongest from Tuesday to Thursday; weekends are spread across the afternoon")}

Weekdays have two sharp peaks, at 8am and from 5pm to 7pm. Weekends have one gentle hill, from late morning to early evening. Commuting is now a midweek habit: at 8am, Friday has {drop_friday:.0f}% fewer hires than Tuesday.

## 7.3 The Christmas Day surprise

{picture("c7-christmas", "Bar chart of hires on Christmas Eve, Christmas Day and Boxing Day each year. Christmas Day is the busiest of the three every year")}

Christmas Eve and Boxing Day are usually among the quietest days of the year. Christmas Day, right between them, isn't. In every year since 2017 it has beaten both. In 2019 there were {xmas["25"][2019]:,} hires, against {xmas["24"][2019]:,} the day before.

The likely reason is simple: there's [no Tube, bus or train](https://www.timeout.com/london/news/heres-the-full-list-of-london-tube-train-and-bus-closures-over-christmas-2024-120924) in London on Christmas Day, while the hire bikes keep running. People ride for longer too. The typical trip in {xmas.index[-1]} took {minutes.iloc[1]:.0f} minutes, against {minutes.iloc[0]:.0f} on Christmas Eve. That suggests many are out for a ride, or crossing town the only way they can.

## What this can't tell us

- The week grid covers {f["period"][0]:%B %Y} to {f["period"][1]:%B %Y} only. It doesn't show whether Fridays were always quieter.
- Seasons mix weather, daylight and holidays. Chapter 5 separates out the weather.
"""


def tomorrow_page(f: dict) -> str:
    summary, kinds, gain = f["summary"], f["situations"], f["gain_pct"]
    hour, day, city = (
        summary[c] for c in ("hour_error", "station_day_pct", "all_stations_day_pct")
    )
    without = hour["model_without_weather"]
    morning = f["morning"]
    christmas = f["days"].loc["2025-12-25"]
    beaten = f["stations_beaten"]
    where = "all" if beaten == f["stations"] else f"{beaten} of the"
    check(
        beats_both_simple_methods=hour["model"] < 0.93 * hour["four_weeks"] < hour["last_week"],
        beats_them_at_nearly_every_station=f["stations_beaten"] >= 0.95 * f["stations"],
        still_above_the_limit=hour["model"] > f["chance"],
        closes_over_half_the_gap=55 < f["gap_closed_pct"] < 75,
        unusual_days_gain_most=gain[["Bank holidays", "Very wet days"]].min() > gain["Weekdays"],
        weather_barely_matters_for_an_hour=without < 1.04 * hour["model"],
        weather_matters_for_a_whole_day=city["model_without_weather"] > 1.4 * city["model"],
        still_best_without_weather=city["model_without_weather"] < city["four_weeks"],
        christmas_day_was_missed=christmas["model"] < 0.6 * christmas["actual"],
        strikes_gain_little=gain["Whole-Tube strikes"] < gain["Weekdays"],
        morning_gain_is_modest=0 < morning["model"] - morning["four_weeks"] < 0.6,
    )
    rows = "\n".join(
        f"| {name} | {hour[m]:.2f} bikes | {day[m]:.0f}% | {city[m]:.0f}% |"
        for m, name in tomorrow.NAMES.items()
    )
    return f"""# 8. Can we predict tomorrow?

**Yes, usefully, but never perfectly.** For a whole day across {f["stations"]} stations, our forecast misses by about {city["model"]:.0f}%, against {city["last_week"]:.0f}% if you just assume tomorrow will look like the same day last week. For one station in one hour, chance gets in the way, and no model can fix that.

## 8.1 Better than two simple guesses

{picture("c8-accuracy", "Bar chart of the average miss for one station in one hour: same hour last week misses most, then the four-week average, then our model. The limit set by chance is lower still")}

The model forecasts every hour of the next day at the {f["stations"]} busiest stations. It was tested on 12 months it had never been trained on, June 2025 to May 2026.

| Average miss | One station, one hour | One station, whole day | All {f["stations"]} stations, whole day |
|---|---:|---:|---:|
{rows}

Over the year, it beats both simple methods at {where} {f["stations"]} stations.

## 8.2 The limit set by chance

A typical hour at one of these stations sees only {summary["average_hires_an_hour"].iloc[0]:.1f} hires. Suppose you knew for certain that a station averages three hires at this hour. Some days there would still be one, and some days five, just by chance.

We can estimate how big that effect is. If people turn up independently, even a perfect forecast would miss by about **{f["chance"]:.1f} bikes** an hour. Last week's figure misses by {hour["last_week"]:.2f} and our model by {hour["model"]:.2f}. So the model closes about {f["gap_closed_pct"]:.0f}% of the gap between the simple guess and the best anyone could do.

{picture("c8-one-station", "Line chart of real and forecast hires in each hour of one week at the busiest station. The forecast follows the daily shape, while real hires jump around it")}

This is an ordinary week at {f["example_name"]}, picked by a fixed rule and not because it went well. The forecast gets the shape of each day, while real hires jump around it.

## 8.3 It earns its keep on unusual days

{picture("c8-kinds-of-day", "Bar chart comparing the average miss of the four-week average and our model on weekdays, weekends, dry days, very wet days, bank holidays and whole-Tube strikes")}

On an ordinary weekday, the average of the last four weeks is already a decent guess, and the model improves on it by {gain["Weekdays"]:.0f}%. On the {kinds["days"]["Bank holidays"]:.0f} bank holidays it improves on it by {gain["Bank holidays"]:.0f}%, and on the {kinds["days"]["Very wet days"]:.0f} very wet days by {gain["Very wet days"]:.0f}%.

Tube strikes are the exception, at {gain["Whole-Tube strikes"]:.0f}%. The model had seen very few before the test year, so it had little to learn from.

{picture("c8-winter", "Line chart of hires a day through winter 2025 to 2026. Our model follows the fall before Christmas and the return in January but misses a jump on Christmas Day; last week's figure lags a week behind")}

Winter shows its strength and its weakness. Last week's figure is always a week late, while the model expects the fall before Christmas and the return in January.

But it badly missed **Christmas Day**: {christmas["actual"]:,.0f} hires, against a forecast of {christmas["model"]:,.0f}. Hire bikes are always busy that day (see [chapter 7](07-the-shape-of-a-year-and-a-week.md)), but the model was only told that it was near Christmas, not which day it was. We found this after the test, so we've left the score as it is. Fixing it now and quoting a better score would be marking our own homework.

## 8.4 Could it help plan the vans?

A little. Bikes pile up at some stations and drain from others, so vans move them around. For each weekday morning, we asked each method to name the 10 stations that would lose the most bikes between 7am and 10am. The model got {morning["model"]:.1f} right on average, against {morning["four_weeks"]:.1f} for the four-week average and {morning["last_week"]:.1f} for last week's figure.

That's only a small gain, because it's mostly the same stations every morning.

## How it works

The model is gradient boosting: hundreds of small decision trees, each correcting the mistakes of the ones before. It sees recent hires at each station, the hour, the day, holidays, Tube strikes and the weather.

- **No peeking.** A forecast only uses hires up to the day before. The stations and settings were chosen on the year before the test year.
- **It starts in October 2022,** because demand was different before the changes in chapter 3.

## What this can't tell us

- **The weather was real, not forecast.** A live system would use a weather forecast, which is sometimes wrong. For one station in one hour that hardly matters: with no weather at all, the average miss only rises from {hour["model"]:.2f} to {without:.2f}. But for a whole day across all {f["stations"]} stations it goes from {city["model"]:.0f}% to {city["model_without_weather"]:.0f}%, because the weather moves every station the same way. That still beats both simple methods. A real forecast should land somewhere in between.
- **It predicts hires, not demand.** Nobody can hire from an empty station, so a forecast of few hires could mean few riders or no bikes.
- **It doesn't know how many bikes are docked,** which real van planning would need.
- **The limit set by chance is an estimate.** People arriving in groups would raise it, and it uses the model's own forecasts as the true averages.
- Days when a station was closed all day aren't scored, and neither is 5 August 2025, when the whole scheme was down.
"""


def compare_page(f: dict) -> str:
    lanes, share, yearly = f["lanes"], f["share"]["share_pct"], f["yearly"]
    track, lane = lanes["main_with_track_pct"], lanes["main_with_track_or_lane_pct"]
    joined, km, london = lanes["largest_piece_pct"], lanes["track_km"], f["london_share"]
    santander, velib = yearly["Santander Cycles"], yearly["Vélib’"]
    ours, paris = f["seasons"]["Santander Cycles"], f["seasons"]["Vélib’"]
    times = velib[2024] / santander[2024]
    check(
        cities_rank_london_paris_amsterdam_copenhagen=track["London"]
        < track["Paris"]
        < track["Amsterdam"]
        < track["Copenhagen"],
        lanes_do_not_change_the_order=lane["London"] < lane["Paris"] < lane["Amsterdam"],
        paris_has_over_twice_londons_share=track["Paris"] > 2 * track["London"],
        amsterdam_has_the_most_track=km.idxmax() == "Amsterdam",
        londons_track_is_scattered=joined["London"] < 25,
        the_others_are_mostly_joined_up=joined.drop("London").min() > 70,
        amsterdam_rides_most=share.idxmax() == "Amsterdam",
        london_rides_least=share.idxmin() == "London",
        london_has_grown=london[2024] > london[2019] > london[2000],
        velib_over_five_times_santander=5 < times < 6,
        velib_about_doubled_since_2019=1.9 < velib[2025] / velib[2019] < 2.1,
        santander_is_down_since_2019=santander[2025] < 0.9 * santander[2019],
        paris_empties_in_august=paris[8] < 0.8 * paris[6],
        london_does_not=ours[8] > 0.9 * ours[6],
    )
    rows = "\n".join(
        f"| {city} | {track[city]:.0f}% | {lane[city]:.0f}% | {km[city]:.0f} km |"
        for city in track.sort_values(ascending=False).index
    )
    sources = "\n".join(
        f"| {city} | {row.share_pct:g}% | {row.year} | [{row.counts}]({row.source}) |"
        for city, row in f["share"].iterrows()
    )
    return f"""# 9. How does London compare?

**Central London has cycle tracks beside {track["London"]:.0f}% of its main roads. Paris has {track["Paris"]:.0f}%, Amsterdam {track["Amsterdam"]:.0f}% and Copenhagen {track["Copenhagen"]:.0f}%.** And while the other three have networks, most of London's track is in short, separate pieces.

## 9.1 Four cities, one ruler

{picture("c9-map", compare.map_alt(lanes))}

Cities count their own networks differently, so their official totals can't be compared. We measured all four ourselves from OpenStreetMap: the same map, the same rules, and a circle of the same size, 5 km around each centre.

| Within 5 km of the centre | Main roads with a track | With a track or a painted lane | Cycle track in total |
|---|---:|---:|---:|
{rows}

A **track** is mapped as separate from the traffic. A **painted lane** is only a line on the road. The percentages on the map count tracks.

To match Paris, central London would need tracks along about {round(f["catch_up_km"] / 5) * 5:.0f} km more of its main roads, counting each side of a divided road.

Amsterdam has the most track, but its old centre has very little. Its streets there are narrow and may be calm enough without, though this map can't tell us that.

## 9.2 A network, or a set of pieces?

{picture("c9-joined-up", f"Rings showing how much of each city's cycle track is in one joined-up piece: Copenhagen {joined['Copenhagen']:.0f}%, Amsterdam {joined['Amsterdam']:.0f}%, Paris {joined['Paris']:.0f}% and London {joined['London']:.0f}%")}

A track that stops halfway leaves you in the traffic. So we asked: if you only used tracks, how much of them could you reach without leaving? We allowed gaps of up to 25 metres, about the width of a junction.

In Copenhagen, {joined["Copenhagen"]:.0f}% of all the track is in one connected piece. In London the largest piece holds only {joined["London"]:.0f}%. Many London routes join their tracks with quiet streets, which this doesn't count, so the real routes are better connected than the tracks alone.

## 9.3 How much do people ride?

{picture("c9-share-of-trips", f"One bike for each trip in 100: Amsterdam {share['Amsterdam']:.0f}, Copenhagen {share['Copenhagen']:.0f}, Paris {share['Paris']:.0f} and London {share['London']:.0f}")}

Amsterdam comes first here, though Copenhagen has tracks beside more of its main roads. This is a rough guide and not a league table, because each city counts different trips:

| City | Trips by bike | Year | What it counts |
|---|---:|---|---|
{sources}

London's figure covers all of Greater London, with far more suburbs than the others, and that pulls it down.

It is rising, though. Cycling went from {london[2000]}% of London trips in 2000 to {london[2019]}% in 2019 and {london[2024]}% in 2024. The spike in 2020 is COVID, when people made far fewer trips by public transport.

{picture("c9-london-share", "Area chart of the share of London trips made by bike from 2014 to 2024. It stays just under 4% until 2019, jumps to 6.2% in 2020, dips to 4% in 2021, then settles at 4.5% to 4.7%")}

## 9.4 Santander and Vélib’

{picture("c9-hire-bikes", "Bar chart of hire bike trips a year from 2018 to 2025. Santander Cycles goes from about 10 million to 9 million, while Vélib’ climbs from 7 million to nearly 50 million")}

Paris's public hire bikes made {velib[2024] / 1e6:.1f} million trips in 2024, more than five times London's {santander[2024] / 1e6:.1f} million. Vélib’ has about doubled since 2019. Santander is {100 * (1 - santander[2025] / santander[2019]):.0f}% down, mostly from the fall in [chapter 3](03-the-sudden-drop.md).

The two schemes aren't the same size. Vélib’ has [about 1,500 stations](https://cdn.paris.fr/paris/2026/06/03/paris_ra2025-deplacements-a-velo-8-pages-19-05-copie-yKdj.pdf) and reaches into the suburbs, against [more than 800](https://content.tfl.gov.uk/travel-in-london-2025-active-travel-trends-acc.pdf) in London. That still leaves each Paris station about three times as busy.

{picture("c9-seasons", "Line chart of trips a day by month for both schemes. They rise and fall together, except that Vélib’ drops sharply in July and August and jumps back in September")}

Through the year the two move together, with one exception: **August**. Paris empties for the summer holidays, and Vélib’ falls {100 * (1 - paris[8] / paris[6]):.0f}% below June. London falls only {100 * (1 - ours[8] / ours[6]):.0f}%.

## How sure are we?

We measured the tracks again with circles of 3, 4 and 6 km, with stricter and looser distances, with different kinds of main road, and with paths where people may also walk left out. London stayed between 15% and 23%, Paris between 41% and 53%, Amsterdam between 66% and 79%, and Copenhagen between 81% and 91%. The order never changed.

The joined-up figures depend more on the gap allowed. From 10 to 100 metres, London goes from 8% to 16%, and stays far behind the rest. Paris and Amsterdam are too close to rank.

## What this can't tell us

- **Whether tracks make people ride.** Cities where many people cycle also build more tracks, and flat land, distances and habits matter too.
- **How good the tracks are.** The map shows that one exists, not how wide, smooth or safe it is.
- **How complete the map is.** Volunteers draw OpenStreetMap, and detail varies from city to city.
- **All hire bikes.** Both cities also have Lime and others, which aren't in these numbers. We found no matching public figures for Amsterdam or Copenhagen.
- Vélib’ leaves out trips of three minutes or less. They are about 4% of Santander's.
"""


PAGES = [
    ("01-when-the-tube-stops", "When the Tube stops", strikes_page),
    ("02-the-map", "The map", map_page),
    ("03-the-sudden-drop", "The sudden drop", drop_page),
    ("04-the-year-the-rush-hour-vanished", "The year the rush hour vanished", covid_page),
    ("05-rain-and-shine", "Rain and shine", weather_page),
    ("06-the-rise-of-the-e-bike", "The rise of the e-bike", ebikes_page),
    ("07-the-shape-of-a-year-and-a-week", "The shape of a year and a week", seasons_page),
    ("08-can-we-predict-tomorrow", "Can we predict tomorrow?", tomorrow_page),
    ("09-how-does-london-compare", "How does London compare?", compare_page),
]
CHART_MODULES = {
    1: strikes,
    3: drop,
    4: covid,
    5: weather,
    6: ebikes,
    7: seasons,
    8: tomorrow,
    9: compare,
}
