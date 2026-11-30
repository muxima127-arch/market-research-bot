# Contributing

Small, focused changes are welcome. This is a research tool: no broker
integrations, no order placement, no profitability claims. PRs that add those
will be declined.

## Setup

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pip install --no-deps -e .
```

## Before opening a PR

```sh
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/mypy
.venv/bin/pytest -q
```

## Rules

- Tests must not need network, keys or accounts. Mock external services
  (see `tests/test_telegram.py` for the pattern).
- A new signal returns `None` when nothing fires. Bad input raises `DataError`.
  Never fold a data problem into "no signal".
- Sample data is synthetic. If you change `scripts/make_sample_data.py`,
  regenerate `sample_data/` and update the README output.
- Never commit tokens or real personal data. `.env.example` holds fake values only.
