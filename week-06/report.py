#!/usr/bin/env python3

import argparse
import csv
import io
import json
import logging
import os
import sys
from datetime import date
from pathlib import Path

import dotenv
import yaml

VERSION = "0.1.0"

# These four are your Layer 1. Leave them here — you will be merging
# config.yaml, the environment and the flags on top of them.
DEFAULTS = {
    "source": str(Path.home() / "de-bootcamp/ostad-de-bootcamp/module-06/data/sales_week3.csv"),
    "top": 5,
    "by": "revenue",
    "group": "item",
}


COLUMNS = ["order_id", "order_date", "customer_name", "item_name",
           "quantity", "amount", "payment", "status"]

GROUP_COLUMN = {
    "item": "item_name",
    "customer": "customer_name",
    "payment": "payment",
}

log = logging.getLogger("report")


class BadRecordError(Exception):
    """This row cannot be used."""


def setup_logging(level_name):
    log.setLevel(logging.DEBUG)
    log.handlers.clear()
    to_screen = logging.StreamHandler()
    to_screen.setLevel(getattr(logging, level_name))
    to_screen.setFormatter(logging.Formatter("   %(levelname)-8s %(message)s"))
    log.addHandler(to_screen)


def parse_row(row):
    """Given to you — same validation as Module 5."""
    if len(row) != len(COLUMNS):
        raise BadRecordError(f"expected {len(COLUMNS)} fields, got {len(row)}")

    rec = {}
    for name, value in zip(COLUMNS, row):
        rec[name] = value.strip()

    if not rec["order_id"]:
        raise BadRecordError("order_id is empty")

    try:
        date.fromisoformat(rec["order_date"])
    except ValueError as err:
        raise BadRecordError(f"bad date: {rec['order_date']!r}") from err

    try:
        rec["quantity"] = int(rec["quantity"])
    except ValueError as err:
        raise BadRecordError(
            f"quantity is not a number: {rec['quantity']!r}") from err

    if rec["quantity"] <= 0:
        raise BadRecordError(f"quantity is zero or negative: {rec['quantity']}")

    try:
        rec["amount"] = float(rec["amount"])
    except ValueError as err:
        raise BadRecordError(f"amount is not a number: {rec['amount']!r}") from err

    return rec






# ------------------------------------------------------------------
def read_rows(path, include_cancelled=False):
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))

    kept = []
    dropped = 0
    cancelled = 0

    for offset, row in enumerate(rows[1:]):
        line_no = offset + 2
        try:
            rec = parse_row(row)
        except BadRecordError as err:
            dropped = dropped + 1
            log.error("line %d dropped — %s", line_no, err)
            continue
        if not include_cancelled and rec["status"] == "cancelled":
            cancelled = cancelled + 1
            continue            
        kept.append(rec)

    return kept, dropped, cancelled 

# ------------------------------------------------------------------
# TODO 3 — make group and by real
#
# Right now this always groups by item_name and always sums amount.
# Use GROUP_COLUMN[group] to pick the column, and sum "amount" for
# revenue or "quantity" for quantity.
#
# Keep the two-key sort. Sorting on the value alone means tied rows
# can swap places between runs, which makes your output impossible
# to diff or test.
# ------------------------------------------------------------------
def rank(records, group, by, top):
    column = GROUP_COLUMN[group]
    field = "amount" if by == "revenue" else "quantity"

    totals = {}
    for rec in records:
        key = rec[column]
        totals[key] = totals.get(key, 0) + rec[field]

    pairs = []
    for key in totals:
        value = totals[key]
        if by == "revenue":
            value = round(value, 2)
        pairs.append((key, value))

    # Sort by value descending, then by name, so a tie never reorders
    # itself between runs. Unstable output breaks diffs and tests.
    pairs.sort(key=lambda pair: (-pair[1], pair[0]))
    return pairs[:top]


def as_table(pairs, group, by):
    lines = [f"{'rank':>4}  {group:<22}{by:>9}"]
    for index, pair in enumerate(pairs, start=1):
        name, value = pair
        cell = f"{value:>9.2f}" if by == "revenue" else f"{value:>9d}"
        lines.append(f"{index:>4}  {name:<22}{cell}")
    return "\n".join(lines)

# ------------------------------------------------------------------
# TODO 7 — the other two formats (done in Level 3)
# ------------------------------------------------------------------
def as_json(pairs, group, by):
    rows = [{group: name, by: value} for name, value in pairs]
    return json.dumps(rows, indent=2)


def as_csv(pairs, group, by):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow([group, by])
    for name, value in pairs:
        cell = f"{value:.2f}" if by == "revenue" else value
        writer.writerow([name, cell])
    return buffer.getvalue().rstrip("\n")


# Dict lookup, not if/elif: a fourth format = one function + one entry.
RENDER = {"table": as_table, "json": as_json, "csv": as_csv}


# ------------------------------------------------------------------
# TODO 4 — mask the key
#
# "sk-demo-0000-not-a-real-key-3f9a"  ->  "sk-demo...3f9a"
# "" or None  ->  "(not set)"
# 11 characters or fewer  ->  all stars
# ------------------------------------------------------------------
def mask(secret):
    """Show just enough of a key to recognise it, never the whole thing."""
    if not secret:
        return "(not set)"
    if len(secret) <= 11:
        return "*" * len(secret)
    return secret[:7] + "..." + secret[-4:]


# ------------------------------------------------------------------
# TODO 5 — load .env and config.yaml (done: 2b yaml, 2c env)
# ------------------------------------------------------------------
def load_env(path):
    """Load .env into the environment. Missing file is fine."""
    dotenv.load_dotenv(path, override=False)


def load_yaml(path):
    """Read config.yaml. Missing file is fine — return {}."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    # Keep only the keys we know; ignore anything else in the file.
    return {key: data[key] for key in ("source", "top", "by", "group")
            if key in data}


# ------------------------------------------------------------------
# TODO 6 — merge the layers, and remember where each value came from
# (done in 2d)
# ------------------------------------------------------------------
ENV_VARS = {
    "source": "REPORT_SOURCE",
    "top": "REPORT_TOP",
    "by": "REPORT_BY",
    "group": "REPORT_GROUP",
}


def resolve_settings(args):
    """Merge defaults < config.yaml < environment < command line.

    Later layers win. Also remember where each value came from,
    so --log-level DEBUG can explain every setting.
    """
    settings = dict(DEFAULTS)
    origin = {key: "default" for key in settings}

    for key, value in load_yaml(args.config).items():
        settings[key] = value
        origin[key] = "config.yaml"

    for key, env_name in ENV_VARS.items():
        if env_name in os.environ:
            settings[key] = os.environ[env_name]
            origin[key] = f"env ({env_name})"

    for key in ("source", "top", "by", "group"):
        value = getattr(args, key)
        if value is not None:
            settings[key] = value
            origin[key] = "command line"

    # YAML and the environment give text, so convert top once, here.
    try:
        settings["top"] = int(settings["top"])
    except (TypeError, ValueError):
        print(f"top must be a whole number, got {settings['top']!r}",
              file=sys.stderr)
        raise SystemExit(2)
    if settings["top"] < 1:
        print(f"top must be at least 1, got {settings['top']}",
              file=sys.stderr)
        raise SystemExit(2)
    if settings["by"] not in ("revenue", "quantity"):
        print(f"by must be revenue or quantity, got {settings['by']!r}",
              file=sys.stderr)
        raise SystemExit(2)
    if settings["group"] not in GROUP_COLUMN:
        print(f"group must be item, customer or payment, "
              f"got {settings['group']!r}", file=sys.stderr)
        raise SystemExit(2)

    return settings, origin


# ------------------------------------------------------------------
# TODO 1 — the flags
#
# Add to the parser below:
#     --source CSV
#     --top N                 type=int
#     --by                    choices revenue, quantity
#     --group                 choices item, customer, payment
#     --include-cancelled     action="store_true"
#     --format                choices table, json, csv   default "table"
#     --out FILE
#     --config YAML           default "week-06/config.yaml"
#
# Give --source, --top, --by and --group no default at all, so that
# None can mean "the user did not type this".
# ------------------------------------------------------------------
def build_parser():
    parser = argparse.ArgumentParser(
        prog="report.py",
        description="Rank ThelaGari sales by revenue or quantity.",
    )
    parser.add_argument("--source", help="path to the sales CSV")
    parser.add_argument("--top", type=int, help="how many rows to show")
    parser.add_argument("--by", choices=["revenue", "quantity"],
                        help="rank by revenue or quantity")
    parser.add_argument("--group", choices=["item", "customer", "payment"],
                        help="group by item, customer, or payment")
    parser.add_argument("--include-cancelled", action="store_true",
                        help="include cancelled orders")
    parser.add_argument("--format", choices=["table", "json", "csv"],
                        default="table", help="output format")
    parser.add_argument("--out", help="write output to this file")
    parser.add_argument("--config", default="week-06/config.yaml",
                        help="path to config.yaml")
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"],
                        default="WARNING", help="how much to show on screen")
    parser.add_argument("--version", action="version",
                        version="ThelaGari report " + VERSION)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    setup_logging(args.log_level)
    load_env("week-06/.env")

    settings, origin = resolve_settings(args)
    for key in ("source", "top", "by", "group"):
        log.debug("%s=%r (from %s)", key, settings[key], origin[key])

    if not os.path.exists(settings["source"]):
        print("source file not found: " + settings["source"], file=sys.stderr)
        return 2

    records, dropped, cancelled = read_rows(
        settings["source"], include_cancelled=args.include_cancelled)
    pairs = rank(records, settings["group"], settings["by"], settings["top"])
    text = RENDER[args.format](pairs, settings["group"], settings["by"])

    total = round(sum(rec["amount"] for rec in records), 2)
    summary = (f"{len(records)} rows counted · {dropped} dropped · "
               f"{cancelled} cancelled · total BDT {total:.2f}")
    api_line = "API key: " + mask(os.environ.get("THELAGARI_API_KEY"))

    if args.out:
        # Data goes to the file; the human summary stays on screen.
        try:
            with open(args.out, "w", encoding="utf-8", newline="") as fh:
                fh.write(text + "\n")
        except OSError as err:
            print(f"could not write {args.out}: {err}", file=sys.stderr)
            return 2
        print(summary)
        print(api_line)
    elif args.format == "table":
        print(text)
        print("\n" + summary)
        print(api_line)
    else:
        # json/csv on stdout must stay machine-readable, so the
        # human summary goes to stderr, not into the data stream.
        print(text)
        print(summary, file=sys.stderr)
        print(api_line, file=sys.stderr)

    # TODO 8 — exit codes: 0 clean, 1 rows dropped, 2 bad settings.
    # A scheduler reads this number; 0 after a failure would report
    # a broken job as a successful one.
    return 1 if dropped else 0


if __name__ == "__main__":
    raise SystemExit(main())
