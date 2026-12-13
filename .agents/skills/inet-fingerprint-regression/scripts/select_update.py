"""Preview the runner's fingerprint update inventory and select one exact store key."""

import argparse
import fcntl
import glob
import hashlib
import json
from pathlib import Path


STORE = Path("tests/fingerprint/store.json")
FIELDS = ("working_directory", "ini_file", "config", "run_number", "sim_time_limit", "ingredients")


def task_key(task):
    sim = task.simulation_task
    config = sim.simulation_config
    ingredient, = task.ingredients_list
    return (config.working_directory, config.ini_file, config.config, sim.run_number,
            sim.sim_time_limit, ingredient)


def select_one(batch, key):
    matches = []
    for task in batch.tasks:
        candidate = task_key(task)
        print(json.dumps(dict(zip(FIELDS, candidate))), flush=True)
        if candidate == key:
            matches.append(task)
    if len(matches) != 1:
        raise ValueError(f"Expected one exact task, found {len(matches)}")
    batch.tasks = matches
    print("Selected:", json.dumps(dict(zip(FIELDS, key))), flush=True)


def check_snapshot(store, entry, key, insert=False):
    rows = json.loads(store.read_text(encoding="utf-8"))
    matches = [row for row in rows if tuple(row[k] for k in FIELDS) == key]
    if insert:
        if matches:
            raise ValueError("Cannot insert an existing fingerprint key")
        if type(entry["run_number"]) is not int:
            raise ValueError("New fingerprints require a numeric run number")
        return
    if len(matches) != 1:
        raise ValueError("Expected one existing store entry with this key")
    for field in ("fingerprint", "test_result"):
        if field not in entry or entry[field] != matches[0][field]:
            raise ValueError(f"Missing or stale {field}. Review the current store entry before continuing.")


def apply_update(batch, options, insert=False):
    # The runner expects KEEP, so even a completed UPDATE can be unexpected.
    results = batch.run(**options).results
    completed = {"INSERT"} if insert else {"KEEP", "UPDATE"}
    return 0 if len(results) == 1 and results[0].result in completed else 1


def companion_args(groups, ingredient, limit, insert, get_args):
    """Keep the group's simulation settings without adding companion writes."""
    for group in groups:
        if group.sim_time_limit != limit:
            continue
        members = {task.ingredients for task in group.tasks if task.fingerprint}
        if insert or ingredient in members:
            combined = {arg for member in members for arg in get_args(member)}
            return sorted(combined.difference(get_args(ingredient)))
    return []


def preview_or_apply(args, entry, batch, options, ingredient_args):
    settings = dict(store=str(STORE.resolve()), entry=entry,
                    mode=args.mode, operation=args.operation, ingredient_args=sorted(set(ingredient_args)),
                    append_args=options.get("append_args", []), cpu_time_limit=options.get("cpu_time_limit"))
    encoded = json.dumps(settings, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(encoded).hexdigest()
    if args.apply is None:
        print("Preview SHA-256:", digest)
        return 0
    if args.apply != digest:
        raise SystemExit("Selection or simulation settings differ from the preview. Review a new preview.")
    return apply_update(batch, options, args.operation == "insert")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("entry", type=Path, help="stored JSON object or six key fields for insertion")
    parser.add_argument("--operation", choices=["update", "insert"], default="update")
    parser.add_argument("--mode", required=True, choices=["debug", "release", "coverage"])
    parser.add_argument("--apply", metavar="PREVIEW_SHA256", help="write only if the preview still matches")
    args = parser.parse_args()
    entry = json.loads(args.entry.read_text(encoding="utf-8"))
    if not isinstance(entry, dict) or not all(
        (type(entry.get(k)) is int and entry[k] >= 0 and k == "run_number")
        or (isinstance(entry.get(k), str) and entry[k].strip()) for k in FIELDS
    ):
        parser.error("Provide all six key fields, preserving the stored run number or filter string")
    key = tuple(entry[k] for k in FIELDS)
    # opp_repl caches the whole store and rewrites it in place. Lock before discovery.
    with STORE.open("rb") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX if args.apply is not None else fcntl.LOCK_SH)
        try:
            check_snapshot(STORE, entry, key, args.operation == "insert")
        except ValueError as error:
            parser.error(str(error))
        return run_selected(args, key, entry)


def run_selected(args, key, entry):
    directory, ini, config, run, limit, ingredient = key
    insert = args.operation == "insert"

    from opp_repl.simulation.project import apply_project_test_defaults
    from opp_repl.simulation.workspace import get_simulation_project, load_opp_file
    from opp_repl.test.fingerprint.task import (
        all_fingerprint_ingredients, collect_fingerprint_test_groups, copy_simulation_task,
        get_ingredients_append_args, get_update_correct_fingerprint_tasks,
    )

    load_opp_file("./inet.opp")
    project = get_simulation_project("inet")
    if not STORE.samefile(project.get_full_path(project.fingerprint_store)):
        raise SystemExit(f"Expected the current checkout's {STORE}")
    # Limit discovery to the requested INI. The default scans every project INI.
    path = glob.escape(str(Path(directory, ini).resolve()))
    configs = project.collect_all_simulation_configs([path], concurrent=False, mode=args.mode, build=False)
    configs = [c for c in configs if c.config == config and c.matches_filter()]
    # A numeric run seeds discovery of the stored string filters for this configuration.
    defaults = apply_project_test_defaults("fingerprint", dict(
        simulation_project=project, mode=args.mode, build=False, concurrent=False, stored_only=not insert,
        simulation_configs=configs, run_number_filter=str(run if type(run) is int else 0),
        sim_time_limit=limit))
    options = dict(defaults, ingredients_list=[ingredient])
    batch = get_update_correct_fingerprint_tasks(**options)
    select_one(batch, key)
    if ingredient in (defaults.get("ingredients_list") or all_fingerprint_ingredients):
        # Discovery can change the simulation's limit. Keep the approved task intact.
        simulation = copy_simulation_task(batch.tasks[0].simulation_task)
        groups = collect_fingerprint_test_groups(simulation, **dict(defaults, stored_only=True))
        extra = companion_args(groups, ingredient, limit, insert, get_ingredients_append_args)
        print("Additional group arguments:", json.dumps(extra), flush=True)
        options["append_args"] = [*extra, *options.get("append_args", [])]
    return preview_or_apply(args, entry, batch, options, get_ingredients_append_args(ingredient))


if __name__ == "__main__":
    raise SystemExit(main())
