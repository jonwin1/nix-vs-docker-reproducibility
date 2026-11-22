#!/usr/bin/env python3
"""Summarize all four similarity CSVs into mean-similarity.csv.

Usage:
    python mean_similarity.py

Groups:
    - within day (same condition)
    - across week (1/2/3)
    - across version (3/2511/2605)
"""

import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev


FIELDS = ("within_day", "across_week", "across_version")


def group(name):
    return Path(name).stem.split("-")[1]


def categories(a, b):
    if a == b:
        yield "within_day"
    if a != b and {a, b} <= {"1", "2", "3"}:
        yield "across_week"
    if a != b and {a, b} <= {"3", "2511", "2605"}:
        yield "across_version"


def main():
    values = defaultdict(list)
    for kind in ("scenarios", "cluster"):
        for environment in ("docker", "nxc"):
            with Path(f"{kind}-{environment}.csv").open(newline="", encoding="utf-8") as file:
                for row in csv.DictReader(file):
                    a, b = group(row["run_a"]), group(row["run_b"])
                    for category in categories(a, b):
                        values[(kind, row["scenario"], environment, category)].append(
                            float(row["similarity"])
                        )

    output = Path("mean-similarity.csv")
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("kind", "scenario", "environment", *FIELDS,
                         *(f"{field}_sd" for field in FIELDS),
                         *(f"{field}_n" for field in FIELDS)))
        for kind, scenario, environment in sorted({key[:3] for key in values}):
            groups = [values[(kind, scenario, environment, category)] for category in FIELDS]
            writer.writerow((kind, scenario, environment,
                             *(f"{mean(v):.4f}" if v else "" for v in groups),
                             *(f"{stdev(v):.4f}" if len(v) > 1 else "" for v in groups),
                             *(len(v) for v in groups)))
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
