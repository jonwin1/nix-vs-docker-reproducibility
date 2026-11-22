#!/usr/bin/env python3
"""Summarize Raftly build results.

Run from the repository root, next to results-<condition>-<run>/build/.
Writes builds.csv (full hashes and diagnostic inputs) and build-overview.csv.
The overview also reports Docker base-image identities or the NXC launcher image.
"""

import csv
import hashlib
import json
from pathlib import Path

CONDITIONS = ("1", "2", "3", "2511", "2605")
METHODS = ("docker", "nxc")
NODES = ("node1", "node2", "node3")


def read_text(path):
    return path.read_text().strip() if path.is_file() else ""


def read_json(path):
    return json.loads(path.read_text()) if path.is_file() else None


def sha(value):
    if value is None:
        return None
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def short(value):
    return value[:8] if value else "NA"


def recorded_source_hash(folder, source_commit):
    files = {}
    for line in read_text(folder / "input-hashes.txt").splitlines():
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            continue
        digest, path = parts
        files[path] = digest
    return sha({"files": files, "source_commit": source_commit}) if files else None


def read_build(folder, method, condition, run):
    result = read_json(folder / "result.json") or {}
    meta = read_json(folder / "metadata.json") or {}
    success = result.get("status") == "success" and result.get("exit_code") == 0
    status = "success" if success else (result.get("status") or "unknown")
    if not success and status == "success":
        status = "failed"  # Conflicting status and exit code.

    hashes = []
    for node in NODES:
        words = read_text(folder / "nodes" / node / "raftly-server.sha256").split()
        if words and len(words[0]) == 64 and all(c in "0123456789abcdefABCDEF" for c in words[0]):
            hashes.append(words[0].lower())
    binary = (hashes[0] if len(hashes) == len(NODES) and len(set(hashes)) == 1 else
              "Nodes differ" if len(hashes) == len(NODES) else None) if success else None

    if method == "docker":
        packages = [set(read_text(folder / "nodes" / node / "apk-packages.txt").splitlines())
                    for node in NODES]
        environment = ({node: sorted(packages[0]) for node in NODES}
                       if all(packages) and all(p == packages[0] for p in packages) else None)
        identities = read_text(folder / "docker-base-image-identities.txt")
        base_images = sha(sorted(identities.splitlines())) if identities else None
        locked_inputs = None
        nxc_base_image = None
    else:
        closure = read_json(folder / "nix-closure.json")
        if isinstance(closure, dict):
            environment = {path: info.get("narHash") for path, info in closure.items()}
        else:
            inventory = read_json(folder / "nix-store-inventory.json")
            environment = ({item["store_path"]: item.get("nar_hash") for item in inventory}
                           if isinstance(inventory, list) else None)
        if not environment or any(value is None for value in environment.values()):
            environment = None
        base_images = None
        locked_inputs = sha(meta.get("nxc_locked_inputs"))
        ids = []
        for node in NODES:
            info = read_json(folder / "nodes" / node / "image-inspect.json")
            if isinstance(info, list) and info and isinstance(info[0], dict):
                ids.append(info[0].get("Id"))
        nxc_base_image = (ids[0] if len(ids) == len(NODES) and all(ids)
                          and len(set(ids)) == 1 else None)
    environment = environment if success else None

    return {
        "method": method, "condition": condition, "run": run, "status": status,
        "success": success, "binary_sha256": binary,
        "environment": environment, "environment_sha256": sha(environment),
        "environment_items": (len(environment["node1"]) if method == "docker" and environment else
                              len(environment) if environment else None),
        "recorded_source_sha256": recorded_source_hash(folder, meta.get("raftly_submodule_commit", "")),
        "docker_base_images_sha256": base_images,
        "nxc_base_image_id": nxc_base_image,
        "nxc_locked_inputs_sha256": locked_inputs,
    }


def missing(method, condition, run):
    return {"method": method, "condition": condition, "run": run,
            "status": "missing", "success": False, "binary_sha256": None,
            "environment": None, "environment_sha256": None,
            "environment_items": None, "recorded_source_sha256": None,
            "docker_base_images_sha256": None, "nxc_base_image_id": None,
            "nxc_locked_inputs_sha256": None}


def write_csv(filename, rows, columns):
    with open(filename, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows([{k: row.get(k) if row.get(k) is not None else "NA" for k in columns}
                          for row in rows])


def common(builds, field, include_failures=False):
    relevant = [b for b in builds if b["status"] != "missing"] if include_failures else [
        b for b in builds if b["success"]]
    if not relevant:
        return None, "NA"
    values = [b[field] for b in relevant]
    if any(value is None for value in values):
        return None, "NA"
    if field == "binary_sha256" and "Nodes differ" in values:
        return None, "Nodes differ"
    signatures = {sha(value) for value in values}
    if len(signatures) != 1:
        return None, f"Varies ({len(signatures)})"
    return values[0], None



def main():
    builds = []
    for method in METHODS:
        for condition in CONDITIONS:
            for run in range(1, 6):
                root = Path(f"results-{condition}-{run}") / "build"
                matches = sorted(root.glob(f"*-{method}-*"))
                if len(matches) > 1:
                    raise SystemExit(f"Multiple {method} builds under {root}")
                builds.append(read_build(matches[0], method, condition, run) if matches
                              else missing(method, condition, run))

    columns = ("method", "condition", "run", "status", "binary_sha256",
               "environment_sha256", "environment_items", "recorded_source_sha256",
               "docker_base_images_sha256", "nxc_base_image_id",
               "nxc_locked_inputs_sha256")
    write_csv("builds.csv", builds, columns)

    overview = []
    for method in METHODS:
        groups = {condition: [b for b in builds if b["method"] == method
                               and b["condition"] == condition] for condition in CONDITIONS}
        for condition in CONDITIONS:
            group = groups[condition]
            recorded = sum(b["status"] != "missing" for b in group)
            successful = sum(b["success"] for b in group)
            binary, b_issue = common(group, "binary_sha256")
            env_hash, e_issue = common(group, "environment_sha256")
            count, c_issue = common(group, "environment_items")
            base_field = "docker_base_images_sha256" if method == "docker" else "nxc_base_image_id"
            base_hash, base_issue = common(group, base_field)
            overview.append({
                "method": method, "condition": condition,
                "builds": f"{successful}/{recorded}" + (f" ({5 - recorded} missing)" if recorded < 5 else ""),
                "binary": b_issue or short(binary),
                "environment": e_issue or (f"{short(env_hash)} ({count})" if not c_issue else c_issue),
                "base_images": base_issue or (short(base_hash.removeprefix("sha256:") if base_hash else None)),
            })
    fields = ("method", "condition", "builds", "binary", "environment", "base_images")
    write_csv("build-overview.csv", overview, fields)
    print("Wrote builds.csv and build-overview.csv")


if __name__ == "__main__":
    main()
