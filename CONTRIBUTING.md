# Contributing

Thanks for your interest. Issues and pull requests are welcome, especially corrections to station names.

## Getting set up

```bash
pip install -e ".[dev]"
```

The tests run on the summary tables in `data/processed/`, so you don't need the full download. To rebuild everything, run `python data/fetch.py` (about 13 GB of downloads). No API keys are needed.

## Before you open a pull request

```bash
ruff check .
ruff format .
python findings/build.py
python report/build.py
pytest
```

CI runs the same checks, and fails if the committed charts or findings don't match the code. The pages in `findings/` and `docs/` are written by the builds. Edit a chapter's text in `cycling/findings/pages.py`, and the site's look in `report/assets/style.css`. The summaries on the site's home page come from the table in the README.

## Station corrections

If two stations should be joined, or are joined by mistake, please open an issue with both names and how you know. Renames live in `data/manual/station_links.csv`, and every row there needs a reason.

## Strikes

To add or correct a strike, edit `data/manual/strikes.csv` and link a source. Use `confirmed` only if the source was written during or after the strike. Then run `python data/fetch.py --only calendar`.

## Style

- Plain, clear names and short docstrings that explain why, not just what.
- Never present an estimate as a fact. If a number is estimated, modelled or projected, say so where it is used.
