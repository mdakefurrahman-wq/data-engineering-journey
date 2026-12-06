
# ============================================================
# LEVEL 2 - Class 10
# CSV processing using ABCs, inheritance and composition
# ============================================================

import csv
import os

from abc import ABC, abstractmethod

from robust_report import (
    PATH,
    OUTDIR,
    COLUMNS,
    BadRecordError,
    parse_row,
    print_summary,
    write_rejected,
    setup_logging,
    level_1,
)


# ============================================================
# ABSTRACT BASE CLASSES
# ============================================================

class Extractor(ABC):
    """Abstract base class for reading source data."""

    def __init__(self, source, logger):
        self.source = source
        self.logger = logger
        self.rows_read = 0

    @abstractmethod
    def extract(self):
        """Read source data and return rows with their line numbers."""
        pass


class Transformer(ABC):
    """Abstract base class for validating and transforming records."""

    def __init__(self, logger):
        self.logger = logger
        self.rejected = []

    @abstractmethod
    def transform(self, rows):
        """Transform raw rows into validated records."""
        pass


class Loader(ABC):
    """Abstract base class for writing processed data."""

    def __init__(self, target, logger):
        self.target = target
        self.logger = logger
        self.rows_written = 0

    @abstractmethod
    def load(self, records):
        """Write records to the configured destination."""
        pass


# ============================================================
# EXTRACTOR IMPLEMENTATION
# ============================================================

class CsvExtractor(Extractor):
    """Extract records from a CSV file."""

    def extract(self):
        """Read CSV rows and preserve their original line numbers."""

        extracted_rows = []

        with open(
            self.source,
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.reader(file)

            # Skip CSV header.
            next(reader, None)

            for line_no, row in enumerate(reader, start=2):
                extracted_rows.append((line_no, row))

        self.rows_read = len(extracted_rows)

        self.logger.info(
            "CsvExtractor read %d rows",
            self.rows_read
        )

        return extracted_rows


# ============================================================
# TRANSFORMER IMPLEMENTATION
# ============================================================

class WeekTransformer(Transformer):
    """Validate sales records using Level 1 shared functions."""

    def __init__(self, logger):
        super().__init__(logger)
        self.seen_ids = set()

    def transform(self, rows):
        """Validate rows and separate accepted and rejected records."""

        good_records = []

        for line_no, row in rows:

            try:
                record = parse_row(row, self.seen_ids)

            except BadRecordError as err:

                rejection = (
                    line_no,
                    type(err).__name__,
                    str(err)
                )

                self.rejected.append(rejection)

                self.logger.error(
                    "Line %d rejected - %s: %s",
                    line_no,
                    type(err).__name__,
                    err
                )

            else:
                good_records.append(record)

                self.seen_ids.add(record["order_id"])

                self.logger.debug(
                    "Line %d accepted",
                    line_no
                )

        return good_records


# ============================================================
# LOADER IMPLEMENTATIONS
# ============================================================

class CsvLoader(Loader):
    """Save validated records into a clean CSV file."""

    def load(self, records):
        """Write accepted records to the output CSV."""

        os.makedirs(
            os.path.dirname(self.target) or ".",
            exist_ok=True
        )

        with open(
            self.target,
            "w",
            encoding="utf-8",
            newline=""
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=COLUMNS
            )

            writer.writeheader()
            writer.writerows(records)

        self.rows_written = len(records)

        self.logger.info(
            "CsvLoader wrote %d records to %s",
            self.rows_written,
            self.target
        )


class RejectLoader(Loader):
    """Save rejected records and their reasons into a CSV file."""

    def load(self, records):
        """Write rejected records to the rejection CSV."""

        write_rejected(self.target, records)

        self.rows_written = len(records)

        self.logger.info(
            "RejectLoader wrote %d rejected records to %s",
            self.rows_written,
            self.target
        )


# ============================================================
# PIPELINE - COMPOSITION
# ============================================================

class Pipeline:
    """
    Coordinate extraction, transformation and loading.

    Pipeline uses composition by receiving objects of the
    Extractor, Transformer and Loader classes.
    """

    def __init__(
        self,
        extractor,
        transformer,
        loaders,
        reject_loader
    ):

        self.extractor = extractor
        self.transformer = transformer
        self.loaders = loaders
        self.reject_loader = reject_loader

    def run(self):
        """Execute the complete data processing pipeline."""

        # Step 1: Extract raw CSV rows.
        rows = self.extractor.extract()

        # Step 2: Validate and transform records.
        records = self.transformer.transform(rows)

        # Step 3: Load accepted records.
        for loader in self.loaders:
            loader.load(records)

        # Step 4: Save rejected records.
        self.reject_loader.load(
            self.transformer.rejected
        )

        return records


# ============================================================
# LEVEL 2 - MAIN PROCESS
# ============================================================

def level_2():
    """Execute Level 2 and return the total sales amount."""

    logger = setup_logging("level2.log")

    # Create pipeline components.
    extractor = CsvExtractor(PATH, logger)

    transformer = WeekTransformer(logger)

    clean_loader = CsvLoader(
        os.path.join(OUTDIR, "orders_week3_clean.csv"),
        logger
    )

    reject_loader = RejectLoader(
        os.path.join(OUTDIR, "rejected_level2.csv"),
        logger
    )

    # Compose components into one pipeline.
    pipeline = Pipeline(
        extractor=extractor,
        transformer=transformer,
        loaders=[clean_loader],
        reject_loader=reject_loader
    )

    logger.info("Level 2 pipeline started")

    # Execute pipeline.
    records = pipeline.run()

    # Print the same summary as Level 1.
    grand_total = print_summary(
        "Level 2 - ThelaGari week 3",
        extractor.rows_read,
        records,
        transformer.rejected
    )

    # Display loader information.
    print()
    print("  Pipeline loading results")

    for loader in pipeline.loaders + [pipeline.reject_loader]:

        print(
            f"  {type(loader).__name__:<15} "
            f"{loader.rows_written:>3} rows -> {loader.target}"
        )

    logger.info(
        "Level 2 finished - total %d, accepted %d, rejected %d",
        extractor.rows_read,
        len(records),
        len(transformer.rejected)
    )

    return grand_total


# ============================================================
# VERIFICATION
# ============================================================

def read_rejections(path):
    """Read rejection CSV data for comparison."""

    with open(path, "r", encoding="utf-8", newline="") as file:
        reader = csv.reader(file)

        next(reader, None)

        return [tuple(row) for row in reader]


def count_source_rows():
    """Count data rows in the original CSV file."""

    with open(
        PATH,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.reader(file)

        next(reader, None)

        return sum(1 for _ in reader)


def verify_results(level1_total, level2_total):
    """Compare Level 1 and Level 2 processing results."""

    level1_rejected = read_rejections(
        os.path.join(OUTDIR, "rejected_level1.csv")
    )

    level2_rejected = read_rejections(
        os.path.join(OUTDIR, "rejected_level2.csv")
    )

    source_rows = count_source_rows()

    # Compare grand totals.
    assert round(level1_total, 2) == round(level2_total, 2), (
        "Sales totals do not match!"
    )

    # Compare rejected records and their reasons.
    assert level1_rejected == level2_rejected, (
        "Rejected records or rejection reasons do not match!"
    )

    # Compare accepted and rejected record counts.
    level1_good = source_rows - len(level1_rejected)
    level2_good = source_rows - len(level2_rejected)

    assert level1_good == level2_good, (
        "Accepted record counts do not match!"
    )

    print()
    print("=" * 60)
    print("  LEVEL 1 vs LEVEL 2 VERIFICATION")
    print("=" * 60)

    print(f"  Total rows       : {source_rows}")
    print(f"  Level 1 accepted : {level1_good}")
    print(f"  Level 2 accepted : {level2_good}")
    print(f"  Level 1 rejected : {len(level1_rejected)}")
    print(f"  Level 2 rejected : {len(level2_rejected)}")
    print(f"  Level 1 sales    : Tk {level1_total:.2f}")
    print(f"  Level 2 sales    : Tk {level2_total:.2f}")

    print()
    print("  All verification checks passed!")
    print("=" * 60)


# ============================================================
# PROGRAM ENTRY POINT
# ============================================================

if __name__ == "__main__":

    # Run Level 1.
    level1_total = level_1()

    print()

    # Run Level 2.
    level2_total = level_2()

    # Compare both implementations.
    verify_results(level1_total, level2_total)

    print()
