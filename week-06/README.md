# Module 6 — Config-driven reporting CLI

`report.py` reads the ThelaGari sales CSV, skips broken rows (logging each
one), excludes cancelled orders unless asked, and prints a ranked report.
Settings resolve in this order, last one winning:

```text
built-in defaults  <  config.yaml  <  environment  <  CLI flags
```

## Run it from a fresh clone

This repo expects the course repo beside it, so the data file is at
`../ostad-de-bootcamp/module-06/data/sales_week3.csv` (see `config.yaml`).

```bash
cd ~/de-bootcamp/data-engineering-journey
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp week-06/.env.example week-06/.env
python3 week-06/report.py
```

Useful variations:

```bash
python3 week-06/report.py --by quantity --top 3
python3 week-06/report.py --group payment
python3 week-06/report.py --include-cancelled --group payment --top 1
python3 week-06/report.py --format json --top 2
python3 week-06/report.py --format csv --out week-06/top_items.csv ; echo $?
python3 week-06/report.py --log-level DEBUG   # shows where each setting came from
```

Exit codes: `0` = ran, nothing dropped · `1` = ran, but rows were
dropped · `2` = bad settings or bad flags.

## Precedence proof (2d)

`config.yaml` says `top: 5`. The environment beats config, and a flag
beats the environment:

```text
$ python3 week-06/report.py --top 2
rank  item                    revenue
   1  Ilish 1kg               4560.00
   2  Miniket Chal 5kg        4341.75

17 rows counted · 6 dropped · 1 cancelled · total BDT 14030.75
API key: sk-demo...3f9a

$ REPORT_TOP=3 python3 week-06/report.py
rank  item                    revenue
   1  Ilish 1kg               4560.00
   2  Miniket Chal 5kg        4341.75
   3  Apel 1kg                1657.50

17 rows counted · 6 dropped · 1 cancelled · total BDT 14030.75
API key: sk-demo...3f9a

$ REPORT_TOP=3 python3 week-06/report.py --top 2
rank  item                    revenue
   1  Ilish 1kg               4560.00
   2  Miniket Chal 5kg        4341.75

17 rows counted · 6 dropped · 1 cancelled · total BDT 14030.75
API key: sk-demo...3f9a
```

(The six `ERROR ... dropped` lines also appear on stderr in every run;
they are omitted above for readability.)

## Secrets check (2c)

`week-06/.env` is in `.gitignore` and is not listed by `git status`,
while `week-06/.env.example` is:

![git status showing .env.example listed and .env absent](git-status.png)

## Reflection

The setting I nearly hard-coded was the source CSV path — my first
version pointed straight at a file on my own machine. I stopped because
that path would not exist for anyone else who cloned the repo, so the
path now lives in `config.yaml` as a relative path, with `--source` and
`REPORT_SOURCE` able to override it. The same thinking applied to
`top`, `by`, and `group`: they are choices a user should be able to
change without editing Python.
