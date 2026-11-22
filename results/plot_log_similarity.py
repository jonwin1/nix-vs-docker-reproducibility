#!/usr/bin/env python3

"""Plot similarity heatmaps for every scenario in the four CSV files.

Usage:
    python plot_log_similarity.py

Writes individual PDFs and a combined 2x2 PDF for split-brain and baseline.
Each heatmap shows five conditions with five runs each, gray means no log.
"""

import csv
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

LABELS = {"1": "W1", "2": "W2", "3": "W3", "2511": "25.11", "2605": "26.05"}
RUNS_PER_CONDITION = 5
SLOTS = [(group, run) for group in LABELS for run in range(1, RUNS_PER_CONDITION + 1)]


def run_key(name):
    _, group, run, *_ = Path(name).stem.split("-", 3)
    return group, int(run)


def similarity_matrix(rows):
    positions = {slot: i for i, slot in enumerate(SLOTS)}
    matrix = np.full((len(SLOTS), len(SLOTS)), np.nan)

    for row in rows:
        i, j = positions[run_key(row["run_a"])], positions[run_key(row["run_b"])]
        matrix[i, i] = matrix[j, j] = 1.0
        matrix[i, j] = matrix[j, i] = float(row["similarity"])

    return matrix


def plot(rows, output):
    matrix = similarity_matrix(rows)
    cmap = plt.get_cmap("viridis").copy()
    cmap.set_bad("lightgray")
    fig, ax = plt.subplots(figsize=(7, 6), layout="constrained")
    image = ax.imshow(matrix, cmap=cmap, vmin=0, vmax=1, interpolation="nearest")

    centers = [i * RUNS_PER_CONDITION + (RUNS_PER_CONDITION - 1) / 2
               for i in range(len(LABELS))]
    ax.set_xticks(centers, LABELS.values())
    ax.set_yticks(centers, LABELS.values())
    ax.xaxis.tick_top()
    ax.tick_params(length=0, pad=8)
    ax.tick_params(axis="y", labelrotation=90)

    for i in range(1, len(LABELS)):
        boundary = i * RUNS_PER_CONDITION - 0.5
        ax.axhline(boundary, color="white", linewidth=1)
        ax.axvline(boundary, color="white", linewidth=1)

    fig.colorbar(image, ax=ax, shrink=0.8, label="Similarity")
    fig.savefig(output, dpi=300)
    plt.close(fig)



def plot_combined(data):
    """Plot a compact 2x2 comparison with shared condition labels and colorbar."""
    cmap = plt.get_cmap("viridis").copy()
    cmap.set_bad("lightgray")
    fig, axes = plt.subplots(2, 2, figsize=(5.2, 4.8))

    # Adjust these to control row/column spacing and outer margins.
    fig.subplots_adjust(left=0.17, right=0.86, top=0.85, bottom=0.07,
                        wspace=0.02, hspace=0)
    centers = [i * RUNS_PER_CONDITION + (RUNS_PER_CONDITION - 1) / 2
               for i in range(len(LABELS))]

    for row, (kind, scenario) in enumerate((
        ("scenarios", "split-brain-2011"), ("cluster", "baseline")
    )):
        for col, environment in enumerate(("docker", "nxc")):
            ax = axes[row, col]
            matrix = similarity_matrix(data[kind, environment].get(scenario, []))
            image = ax.imshow(matrix, cmap=cmap, vmin=0, vmax=1,
                              interpolation="nearest")
            ax.tick_params(length=0, pad=3, labelsize=7)

            # Conditions are identical across panels: show them only
            # above the top row and to the left of the left column.
            if row == 0:
                ax.set_xticks(centers, LABELS.values())
                ax.xaxis.tick_top()
                ax.set_title(("Docker", "NXC")[col], fontsize=9, pad=20)
            else:
                ax.set_xticks([])
            if col == 0:
                ax.set_yticks(centers, LABELS.values(), rotation=90)
                ax.set_ylabel(("Split-brain", "Baseline")[row],
                              fontsize=9, labelpad=7)
            else:
                ax.set_yticks([])

            for i in range(1, len(LABELS)):
                boundary = i * RUNS_PER_CONDITION - 0.5
                ax.axhline(boundary, color="white", linewidth=0.6)
                ax.axvline(boundary, color="white", linewidth=0.6)

    # Fixed colorbar position does not change subplot dimensions.
    colorbar_ax = fig.add_axes((0.89, 0.20, 0.025, 0.52))
    fig.colorbar(image, cax=colorbar_ax, label="Similarity")
    fig.savefig("heatmap-combined.pdf", bbox_inches="tight", pad_inches=0.03)
    plt.close(fig)


def main():
    data = {}
    for kind in ("scenarios", "cluster"):
        for environment in ("docker", "nxc"):
            path = Path(f"{kind}-{environment}.csv")
            by_scenario = defaultdict(list)
            with path.open(newline="", encoding="utf-8") as file:
                for row in csv.DictReader(file):
                    by_scenario[row["scenario"]].append(row)
            data[kind, environment] = by_scenario
            for scenario, rows in sorted(by_scenario.items()):
                output = Path(f"heatmap-{path.stem}-{scenario}.pdf")
                plot(rows, output)
                print(f"Wrote {output}")

    plot_combined(data)
    print("Wrote heatmap-combined.pdf")


if __name__ == "__main__":
    main()
