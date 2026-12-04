# Contributing

Use the [date correction form](https://github.com/philipp-gandolfi/tax-bill-clock/issues/new?template=data-correction.yml)
to report a missing or disputed milestone. Include the year, township or countywide scope,
field, official link, and page or row. Say whether the date is scheduled or an observed
event. Use public sources and keep property records and personal information out of issues.

For a data change, update the appropriate CSV and source register together. Preserve an
earlier schedule if a documented actual date differs, using the observation format in
the contract. Regenerate annual reports and the site with `python scripts/build_reports.py`
after installing the project in editable mode. Run `tax-bill-clock check`, `pytest -q`,
`ruff check src tests scripts`, `ruff format --check src tests scripts`, and `mypy`.
