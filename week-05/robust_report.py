
# ============================================================
# LEVEL 1 - Class 9
# CSV processing using functions, exceptions and logging
# ============================================================

import csv
import logging
import math
import os
from datetime import date


# ============================================================
# FILE PATHS
# ============================================================

PATH = os.path.join(
    "ostad-de-bootcamp",
    "module-05",
    "data",
    "sales_week3_dirty.csv"
)

OUTDIR = os.path.join(
    "data-engineering-journey",
    "week-05",
    "output"
)

os.makedirs(OUTDIR, exist_ok=True)


# ============================================================
# CONSTANTS
# ============================================================

COLUMNS = [
    "order_id",
    "order_date",
    "customer_name",
    "item_name",
    "quantity",
    "amount",
    "payment",
    "status"
]

PAYMENTS = {
    "bkash",
    "nagad",
    "rocket",
    "card",
    "cash on delivery"
}


# ============================================================
# CUSTOM EXCEPTIONS
# ============================================================

class BadRecordError(Exception):
    """Base exception for invalid CSV records."""


class MissingFieldError(BadRecordError):
    """Raised when a required field is missing."""


class BadValueError(BadRecordError):
    """Raised when a field contains an invalid value."""


class DuplicateOrderError(BadRecordError):
    """Raised when an order ID has already been accepted."""


class TransientError(Exception):
    """Raised for temporary errors that may succeed on retry."""


# ============================================================
# LOGGING
# ============================================================

def setup_logging(filename):
    """Configure file and console logging."""

    os.makedirs(OUTDIR, exist_ok=True)

    logger = logging.getLogger("thelagari.assignment")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    # Close old handlers before replacing them.
    for handler in logger.handlers[:]:
        handler.close()
        logger.removeHandler(handler)

    file_handler = logging.FileHandler(
        os.path.join(OUTDIR, filename),
        mode="w",
        encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)-8s %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
    )

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(
        logging.Formatter("   %(levelname)s %(message)s")
    )

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


log = setup_logging("level1.log")


# ============================================================
# ROW VALIDATION
# ============================================================

def parse_row(row, seen_ids):
    """
    Validate and convert one CSV row.

    Args:
        row: Raw CSV row containing field values.
        seen_ids: Set of previously accepted order IDs.

    Returns:
        A validated dictionary containing the order data.

    Raises:
        MissingFieldError: If a required field is empty or missing.
        BadValueError: If a field contains an invalid value.
        DuplicateOrderError: If the order ID already exists.
    """

    if len(row) != len(COLUMNS):
        raise MissingFieldError(
            f"Expected {len(COLUMNS)} columns, got {len(row)}"
        )

    record = {
        name: value.strip()
        for name, value in zip(COLUMNS, row)
    }

    # Check required fields.
    for field, value in record.items():
        if not value:
            raise MissingFieldError(
                f"Required field '{field}' is empty"
            )

    # Check duplicate order IDs.
    if record["order_id"] in seen_ids:
        raise DuplicateOrderError(
            f"Order ID {record['order_id']} already exists"
        )

    # Validate order date.
    try:
        date.fromisoformat(record["order_date"])
    except ValueError as err:
        raise BadValueError(
            f"Invalid order date: {record['order_date']!r}"
        ) from err

    # Validate quantity.
    try:
        record["quantity"] = int(record["quantity"])
    except ValueError as err:
        raise BadValueError(
            f"Quantity must be a whole number: {record['quantity']!r}"
        ) from err

    if record["quantity"] <= 0:
        raise BadValueError(
            f"Quantity must be greater than zero: {record['quantity']}"
        )

    # Validate amount.
    try:
        record["amount"] = float(record["amount"])
    except ValueError as err:
        raise BadValueError(
            f"Amount must be a number: {record['amount']!r}"
        ) from err

    if not math.isfinite(record["amount"]):
        raise BadValueError(
            f"Amount must be a finite number: {record['amount']!r}"
        )

    # Normalize and validate payment method.
    record["payment"] = record["payment"].lower()

    if record["payment"] not in PAYMENTS:
        raise BadValueError(
            f"Unknown payment method: {record['payment']!r}"
        )

    # Normalize status.
    record["status"] = record["status"].lower()

    return record


# ============================================================
# SUMMARY REPORT
# ============================================================

def print_summary(title, total, records, rejected):
    """
    Print sales summary and return the grand sales amount.

    Cancelled orders are excluded from sales calculations.
    """

    sales = [
        record for record in records
        if record["status"] != "cancelled"
    ]

    cancelled = len(records) - len(sales)

    totals = {}

    for record in sales:
        payment = record["payment"]

        totals[payment] = (
            totals.get(payment, 0.0) + record["amount"]
        )

    grand = round(sum(totals.values()), 2)

    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)

    print(f"  Total rows     : {total}")
    print(
        f"  Good rows      : {len(records)} "
        f"(of which cancelled: {cancelled})"
    )
    print(f"  Rejected rows  : {len(rejected)}")
    print(f"  Sales amount   : Tk {grand:.2f} (cancelled not counted)")

    print()
    print("  Rejected")

    for line_no, error_type, reason in rejected:
        print(
            f"    line {line_no:>3} "
            f"{error_type:<20} {reason}"
        )

    print()
    print("  Sales by payment")

    for payment in sorted(totals):
        print(f"    {payment:<18} Tk {totals[payment]:.2f}")

    print()

    failure_rate = len(rejected) / total if total else 0.0

    flag = (
        "ABOVE LIMIT - check before publishing"
        if failure_rate > 0.05
        else "ok"
    )

    print(
        f"  Failure rate   : {failure_rate:.1%} "
        f"(limit 5%) -> {flag}"
    )

    print("=" * 60)

    return grand


# ============================================================
# REJECTED RECORDS
# ============================================================

def write_rejected(path, rejected):
    """Write rejected records and their reasons to a CSV file."""

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)

        writer.writerow([
            "line_no",
            "error_type",
            "reason"
        ])

        writer.writerows(rejected)


# ============================================================
# LEVEL 1 - MAIN PROCESS
# ============================================================

def level_1():
    """
    Read, validate and process the dirty sales CSV.

    Valid records are collected for reporting.
    Invalid records are logged and written to a rejection CSV.

    Returns:
        The total sales amount, excluding cancelled orders.
    """

    records = []
    rejected = []
    seen_ids = set()

    # Read input file.
    with open(PATH, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)

        # Skip header.
        next(reader, None)

        log.info("Level 1 processing started")

        for line_no, row in enumerate(reader, start=2):

            try:
                record = parse_row(row, seen_ids)

            except BadRecordError as err:

                rejection = (
                    line_no,
                    type(err).__name__,
                    str(err)
                )

                rejected.append(rejection)

                log.error(
                    "Line %d rejected - %s: %s",
                    line_no,
                    type(err).__name__,
                    err
                )

            else:
                records.append(record)
                seen_ids.add(record["order_id"])

                log.debug("Line %d accepted", line_no)

    # Save rejected records.
    rejected_path = os.path.join(
        OUTDIR,
        "rejected_level1.csv"
    )

    write_rejected(rejected_path, rejected)

    log.info(
        "Level 1 finished - total %d, accepted %d, rejected %d",
        len(records) + len(rejected),
        len(records),
        len(rejected)
    )

    # Print final report.
    return print_summary(
        "Level 1 - ThelaGari week 3",
        len(records) + len(rejected),
        records,
        rejected
    )


# ============================================================
# PROGRAM ENTRY POINT
# ============================================================

if __name__ == "__main__":

    grand_total = level_1()

    print()
    print(f"Level 1 completed. Total sales: Tk {grand_total:.2f}")
