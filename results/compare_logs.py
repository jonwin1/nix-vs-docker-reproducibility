#!/usr/bin/env python3
"""Compare event sequences and calculate similarity score.

Usage:
    python compare_logs.py

Outputs:
    scenarios-docker.csv
    scenarios-nxc.csv
    cluster-docker.csv
    cluster-nxc.csv
"""

import csv
import re
from collections import defaultdict
from difflib import SequenceMatcher
from itertools import combinations
from pathlib import Path

RAFT_LINE = re.compile(r"^\d{4}-\d{2}-\d{2}T[^\t]+\t(?:DEBUG|INFO|WARN|ERROR)\t")
NODE = re.compile(r"\bnode\d+\b")
ELAPSED = re.compile(r"^\[\d+(?:\.\d+)?s\]\s*")
STATE_TOTALS = re.compile(r"\bterm=\d+\s+|/(?:t|c|a)=\d+(?=/|\s|$)")
METADATA = ("=", "Scenario:", "Started at:", "Finished at:", "Log:")


def read_scenarios(path):
    scenarios = {}
    events = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("Scenario: "):
            events = []
            scenarios[line.removeprefix("Scenario: ").strip()] = events
        elif events is None:
            continue
        elif RAFT_LINE.match(line):
            events.append(NODE.sub("node", line.split("\t", 1)[1]))
        elif line.startswith("RESULT: "):
            events.append(NODE.sub("node", line.split(" (", 1)[0]))
            events = None
    return scenarios


def read_cluster(path):
    parts = path.stem.rsplit("-", 3)
    if len(parts) != 4:
        raise ValueError("Expected <scenario>-<timestamp>-<id>-<id>.log")
    scenario = parts[0]
    run_id = ""
    events = []
    for line in path.read_text(encoding="utf-8").splitlines():
        event = ELAPSED.sub("", line).strip()
        if event.startswith("Run ID: "):
            run_id = event.removeprefix("Run ID: ")
            continue
        if not event or event.startswith(METADATA) or event == "Exit code: 0":
            continue
        event = NODE.sub("node", event.replace(f"key={run_id}-", "key="))
        if event.startswith("STATE "):
            event = STATE_TOTALS.sub("", event)
            head, separator, nodes = event.partition(" nodes=")
            event = head + separator + " ".join(sorted(nodes.split()))
        events.append(event)
    return {scenario: events}


def similarity(a, b):
    forward = SequenceMatcher(None, a, b, autojunk=False).ratio()
    reverse = SequenceMatcher(None, b, a, autojunk=False).ratio()
    return round((forward + reverse) / 2, 4)


def compare(results, kind, environment):
    folder = "scenarios" if kind == "scenarios" else (
        "cluster-tests" if environment == "docker" else "cluster"
    )
    read = read_scenarios if kind == "scenarios" else read_cluster
    by_scenario = defaultdict(list)
    file_count = 0

    for result in results:
        for path in sorted((result / environment / folder).glob("*.log")):
            try:
                scenarios = read(path)
            except (OSError, ValueError) as error:
                raise SystemExit(f"{path}: {error}") from error
            if not scenarios:
                print(f"Warning: no scenarios in {path}")
            file_count += 1
            run = f"{environment}-{result.name.removeprefix('results-')}"
            for scenario, events in scenarios.items():
                name = f"{run}-scenarios.log" if kind == "scenarios" else f"{run}-{scenario}.log"
                by_scenario[scenario].append((name, events))

    output = Path(f"{kind}-{environment}.csv")
    count = 0
    with output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["scenario", "run_a", "run_b", "events_a", "events_b", "similarity"])
        for scenario, runs in sorted(by_scenario.items()):
            if kind == "scenarios" and len(runs) < file_count:
                print(f"Warning: {scenario} is missing from some {environment} files")
            for (run_a, a), (run_b, b) in combinations(runs, 2):
                if not a or not b:
                    print(f"Warning: no events for {scenario} in {run_a} or {run_b}")
                    continue
                writer.writerow([scenario, run_a, run_b, len(a), len(b), similarity(a, b)])
                count += 1
    print(f"{output}: {count} comparisons")


def main():
    results = sorted(path for path in Path(".").glob("results-*") if path.is_dir())
    if not results:
        raise SystemExit("No results-* directories found")
    for kind in ("scenarios", "cluster"):
        for environment in ("docker", "nxc"):
            compare(results, kind, environment)


if __name__ == "__main__":
    main()
