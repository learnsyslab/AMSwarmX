#!/usr/bin/env python3
"""Run AMSwarmX trials headless and compare them with Fig. 6 of the paper.

Each configuration is one run of the authors' node. The node takes its
parameters and maps from the `amswarmx` package folder, so every run gets its
own small copy of that package (own YAML and data folder) placed first in
ROS_PACKAGE_PATH; the original files are never changed.
"""
import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import time

import yaml

PKG = "/ws/src/amswarmx"
DRONES = [10, 20, 30, 40, 50]
# Read from Fig. 6 (60 trials per point). Its axis for the computation time says ms, but the
# values (about 0.002) are seconds, as printed by the code; here they are in ms.
PAPER = {
    "amswarmx": {"success": [98.3, 100, 88.3, 90, 68.3],
                 "mission": [14.3, 16.4, 16.7, 17.2, 18.4],
                 "comp": [1.9, 1.7, 1.7, 1.6, 1.6]},
    "amswarmed": {"success": [83.3, 75, 65, 55, 36.7],
                  "mission": [21.5, 25.3, 27.6, 28.2, 32.6],
                  "comp": [16.5, 21.6, 25.5, 30.9, 35.5]},
}
ANSI = re.compile(r"\x1b\[[0-9;]*m")
NUMBER = r"([-+0-9.e]+)"


def make_package(folder, overrides):
    """Copy what the node reads at run time and apply the YAML overrides."""
    os.makedirs(os.path.join(folder, "params"))
    shutil.copy(os.path.join(PKG, "package.xml"), folder)
    os.symlink(os.path.join(PKG, "world"), os.path.join(folder, "world"))
    with open(os.path.join(PKG, "params/config_am_swarm.yaml")) as handle:
        text = handle.read()
    for key, value in overrides.items():
        text, count = re.subn(r"(?m)^%s:(\s*)[^#\s]+" % re.escape(key),
                              lambda m, k=key, v=value: "%s:%s%s" % (k, m.group(1), v),
                              text)
        if count != 1:
            raise ValueError("parameter %s found %d times" % (key, count))
    yaml.safe_load(text)
    with open(os.path.join(folder, "params/config_am_swarm.yaml"), "w") as handle:
        handle.write(text)


def new_trial(index):
    return {"trial": index, "outcome": "unfinished", "mission_s": "",
            "comp_ms": "", "min_agent_m": "", "min_obs_m": "", "bounds_warnings": 0}


def parse(line, trials):
    """Update the list of trials with one line of the node's output."""
    match = re.search(r"Configuration (\d+)", line)
    if match:
        trials.append(new_trial(int(match.group(1))))
        return
    if not trials:
        return
    trial = trials[-1]
    if "SUCCESS!" in line:
        trial["outcome"] = "success"
    elif "Collision between agent" in line:
        trial["outcome"] = "collision_obstacle" if "static obstacle" in line \
            else "collision_agent"
    elif "Goal not Reached" in line:
        trial["outcome"] = "timeout"
    elif "bounds not satisfied" in line:
        trial["bounds_warnings"] += 1
    for key, label, scale in (("mission_s", "Mission completion time", 1),
                              ("comp_ms", "Average run time per agent", 1000),
                              ("min_agent_m", "Smallest inter-agent dist", 1),
                              ("min_obs_m", "Smallest obs-agent dist", 1)):
        match = re.search(label + " = " + NUMBER, line)
        if match:
            trial[key] = round(float(match.group(1)) * scale, 4)


def run(name, world, overrides, out, limit):
    """Run the node once; return its trials and the package folder used."""
    folder = os.path.join(out, name)
    shutil.rmtree(folder, ignore_errors=True)
    make_package(folder, overrides)
    for method in ("amswarmX", "amswarmED"):
        os.makedirs(os.path.join(folder, "data", world, "ours", method))
    env = dict(os.environ)
    env["ROS_PACKAGE_PATH"] = folder + ":" + env["ROS_PACKAGE_PATH"]
    env["ROS_LOG_DIR"] = os.path.join(folder, "roslog")
    trials = []
    start = time.time()
    command = ["timeout", "-k", "20", str(limit), "roslaunch", "/demo/headless.launch",
               "world_file_name:=%s.bt" % world]
    with open(os.path.join(folder, "node.log"), "w") as log:
        with subprocess.Popen(command, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True) as proc:
            for line in proc.stdout:
                line = ANSI.sub("", line)
                log.write(line)
                log.flush()
                parse(line, trials)
    print("[demo] %s: %d trials in %.0f s" % (name, len(trials), time.time() - start))
    return trials, folder


def mean(values):
    return sum(values) / len(values) if values else float("nan")


def read_rows(path):
    with open(path) as handle:
        return [[float(v) for v in line.split()] for line in handle if line.strip()]


def reference(out, limit):
    """Default configuration against the result files shipped by the authors."""
    trials, folder = run("reference", "room", {}, out, limit)
    info = os.path.join(folder, "data/config_sim_info.txt")
    if not os.path.exists(info):
        print("[demo] reference trial: no result file, outcome", trials)
        return False
    ours, theirs = read_rows(info), read_rows(os.path.join(PKG, "data/config_sim_info.txt"))
    # rows 5.. are the start and goal positions
    worst = max(abs(a - b) for x, y in zip(ours[5:], theirs[5:]) for a, b in zip(x, y))
    bundled = read_rows(os.path.join(PKG, "data/config_sim_results.txt"))[-9:]
    mission = trials[0]["mission_s"]
    good = len(ours) == len(theirs) and worst < 1e-3 \
        and abs(mission / bundled[0][0] - 1) <= 0.05
    print("[demo] reference trial (room.bt, 10 drones): start/goal max difference %.2g m; "
          "mission %.3f s (bundled %.3f); min inter-agent %.4f m (bundled %.4f); "
          "comp/agent %.2f ms (bundled %.2f): %s"
          % (worst, mission, bundled[0][0], trials[0]["min_agent_m"], bundled[6][0],
             trials[0]["comp_ms"], bundled[2][0] * 1000, "ok" if good else "DIFFERENT"))
    return good


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", action="store_true")
    parser.add_argument("--worlds", nargs="*", default=["bookstore", "room"])
    parser.add_argument("--drones", nargs="*", type=int, default=[10])
    parser.add_argument("--trials", type=int, default=30, help="2 or more")
    parser.add_argument("--methods", nargs="*", default=["amswarmx"], choices=sorted(PAPER))
    parser.add_argument("--set", nargs="*", default=[], metavar="KEY=VALUE",
                        help="further changes to config_am_swarm.yaml")
    parser.add_argument("--tag", default="", help="prefix for the run names")
    parser.add_argument("--limit", type=int, default=3500, help="seconds per run")
    parser.add_argument("--judge", action="store_true", help="print a PASS/FAIL line")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    good = reference(args.out, args.limit) if args.reference else True
    for method in args.methods:
        for drones in args.drones:
            done = []
            for world in args.worlds:
                name = "%s%s_%s_%d" % (args.tag, method, world, drones)
                overrides = {"num_drone": drones, "trials": args.trials,
                             "sfcc": "true" if method == "amswarmed" else "false"}
                overrides.update(item.split("=", 1) for item in args.set)
                trials, folder = run(name, world, overrides, args.out, args.limit)
                with open(os.path.join(folder, "trials.csv"), "w", newline="") as handle:
                    writer = csv.DictWriter(handle, list(new_trial(0)))
                    writer.writeheader()
                    writer.writerows(trials)
                if len(trials) != args.trials or trials[-1]["outcome"] == "unfinished":
                    print("[demo] WARNING: %s is incomplete" % name)
                    good = False
                done += [t for t in trials if t["outcome"] != "unfinished"]
            wins = [t for t in done if t["outcome"] == "success"]
            rate = 100.0 * len(wins) / max(len(done), 1)
            mission = mean([t["mission_s"] for t in wins])
            text = "[demo] %s%s N=%d: success %d/%d = %.1f %%, mission %.2f s, comp/agent %.2f ms" \
                % (args.tag, method, drones, len(wins), len(done), rate, mission,
                   mean([t["comp_ms"] for t in wins]))
            if drones in DRONES:
                paper = {k: v[DRONES.index(drones)] for k, v in PAPER[method].items()}
                text += " | paper (both rooms) %.1f %%, %.1f s, %.1f ms" \
                    % (paper["success"], paper["mission"], paper["comp"])
                good = good and abs(rate - paper["success"]) <= 10 \
                    and abs(mission / paper["mission"] - 1) <= 0.15
            print(text)
    if args.judge:
        print("[demo] RESULT: %s" % ("PASS" if good else "FAIL"))
        return 0 if good else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
