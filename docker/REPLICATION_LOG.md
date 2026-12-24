---
venue: ICRA
year: 2024
repo: utiasDSL__AMSwarmX
url: https://github.com/utiasDSL/AMSwarmX
commit: 522d340
paper: "AMSwarmX: Safe Swarm Coordination in CompleX Environments via Implicit Non-Convex Decomposition of the Obstacle-Free Space"
languages: C++
ros: ROS 1 Noetic
upstream_docker: none
replication_files: Dockerfile, .dockerignore, docker/benchmark.py, docker/run_demo.sh, docker/entrypoint.sh, docker/headless.launch
base_image: ros:noetic-ros-base-focal
gpu_required: "no"
data: bundled (Octomaps, one reference result)
demo: "bundled reference trial plus the paper's Fig. 6 at 10 drones (60 random trials in bookstore and room), with the shipped and with the supplementary parameters"
run_command: "docker build -t osrr/utiasdsl__amswarmx:demo . && docker run --rm --network none osrr/utiasdsl__amswarmx:demo"
result: partial
result_detail: "Fig. 6, 60 trials per size, N=10/20/30/40/50: with the supplementary PDF's parameters mission time 14.4/16.4/16.7/17.4/17.9 s (paper 14.3/16.4/16.7/17.2/18.4), success 98/100/85/77/65 % (paper 98/100/88/90/68; no difference is beyond chance with 60 trials); with the shipped YAML missions are 19-25 % shorter than the paper, so the pre-set criterion (and the demo) FAILS; comparison with the baselines not reproduced (AMSwarmED only at N=10 with the shipped YAML, LSC-Planner not run)"
fixes: "thirdparty built and sourced before amswarmx (as in the README); segfault at step 0 with 40-50 drones (uninitialised flag in the display code) patched in the image; busy-loop thread of main() emptied in the image; headless launch without RViz; result folders created"
image_size: 4.15 GB
build_minutes: 9
work_minutes: 343
date: "2026-12-23"
---

## Summary

The authors' planner and its built-in simulation were run headless on the two maps of the paper's Fig. 6, with 30
random trials per map and swarm size (10 to 50 drones), as in the paper. The YAML file in the repository does not hold the
paper's parameters: with it, success rates are close to the paper up to 40 drones, but missions finish 19-25 % sooner.
With the three values listed in the repository's supplementary PDF (`weight_goal` 50000, `kappa` 2, `vel_max` 1.73),
mean mission times agree with Fig. 6 within 3 % at all five sizes, and success rates within 4 points except at 40
drones (46 of 60 against 54 of 60, which with 60 trials is not beyond chance: Fisher's exact test, p = 0.085). With 40 or 50 drones the unmodified node usually died with a segmentation fault at start;
the cause is in the display code and is patched in the image.

The result is partial: the criterion fixed before the first run fails, the comparison with the baselines is not
reproduced (AMSwarmED was run only at 10 drones and with the shipped YAML, which supports no conclusion; LSC-Planner is not in the
repository), and computation times come from a shared, loaded machine.

## Repository

HEAD 522d340. `amswarmx/` is the planner with its simulation loop, `thirdparty/` holds modified copies of DecompUtil,
jps3d, decomp_ros and RViz plugins. All settings are in `amswarmx/params/config_am_swarm.yaml`. `sfcc: true` selects convex polyhedra
instead of the proposed method, which is the paper's AMSwarmED baseline. Start and goal positions are drawn with a fixed
seed (0), so a run with `trials: 30` is always the same 30 problems. The maps `bookstore.bt` and `room.bt` are the two of
Fig. 5/6. The simulation is kinematic (the planned jerk is integrated); there is no Gazebo and no noise.

## Steps

1. Read the code, the paper (arXiv 2310.09195) and the supplementary PDF. The paper has no tables; Fig. 6 (success
   rate, computation time per agent, mission time against 10-50 agents) is the target. Its values were read from the
   figure (success rates are multiples of 1/60). The axis of the computation time says ms, but its values (about 0.002) are
   seconds, as the code prints them; they are given in ms here.
2. Criterion, written before the first build:
   - A: the default configuration gives the start/goal positions of the bundled `data/config_sim_info.txt` and a mission time within 5 % of the bundled 11.925 s;
   - B: AMSwarmX success rate within 10 points of the paper at every size;
   - C: mean mission time within 15 % at every size;
   - D: AMSwarmED has a lower success rate and longer missions at every size that is run;
   - E: computation time ratio AMSwarmED/AMSwarmX at least 10 (paper: 21).

   Primary configuration: the YAML as shipped. The supplementary PDF's values were planned as a secondary series, reported apart.
3. First build failed: `Could not find a package configuration file provided by "decomp_ros_utils"`. `amswarmx/package.xml`
   does not declare its dependencies; the thirdparty workspace must be sourced before the second build. The README describes exactly this order, so it is not a defect.
4. `main()` starts a thread with `while(1);` that burns one core for nothing. It is emptied in the image.
5. Sizes 10-30 ran without crashes. With 40 and 50 drones all four runs (two maps, two sizes) died with exit code -11,
   three of them in the first trial and one in the third. A debugger showed a null pointer in
   `AMSwarmX::publishDataAlgorithm()` at the first step: `run_am_swarm.cpp:697` reads `prob_data[0].sfcc`, which is set
   only later by `deployAgent()`, and line 725 then reads the still empty `x_anchor`. Whether it crashes depends on what
   was in memory (2 of 12 starts under the debugger with 50 drones). The outline of the free space, which is computed there, is not published at the first step
   anyway, so the image skips them there. After the patch the 60 trials with 10 drones gave the same outcomes, mission
   times and distances as before it, and all later runs finished.
6. Shipped YAML, AMSwarmX, sizes 10-50 (sizes 20 and 30 ran in the image before the patch of step 5).
7. The missions were too short, so one exploratory run tried `dist_stop: 0.01` (value of the first commit) at 10 drones:
   0 of 60 succeed (59 timeouts, 1 collision). That is not the explanation.
8. Supplementary PDF values at 10 and 20 drones: mission times match the paper. Because of that result the series was
   extended to 30, 40 and 50 drones.
9. AMSwarmED with the shipped YAML at 10 drones: 92 minutes for 60 trials on 2 CPUs.

## Result

AMSwarmX, 60 trials per size (30 bookstore + 30 room). Mission time is the mean over successful trials.

| Drones | Success, paper | shipped YAML | suppl. PDF | Mission [s], paper | shipped YAML | suppl. PDF |
|---|---|---|---|---|---|---|
| 10 | 98.3 % | 98.3 % (59) | 98.3 % (59) | 14.3 | 11.59 | 14.38 |
| 20 | 100 % | 100 % (60) | 100 % (60) | 16.4 | 13.03 | 16.36 |
| 30 | 88.3 % | 91.7 % (55) | 85.0 % (51) | 16.7 | 13.24 | 16.73 |
| 40 | 90.0 % | 81.7 % (49) | 76.7 % (46) | 17.2 | 13.43 | 17.39 |
| 50 | 68.3 % | 56.7 % (34) | 65.0 % (39) | 18.4 | 13.86 | 17.91 |

All failures are collisions between drones, except 4 timeouts (supplementary values, bookstore, 50 drones); no drone hit an obstacle.
Successes per map (of 30), bookstore / room: shipped 30/29, 30/30, 28/27, 27/22, 25/9; supplementary 30/29, 30/30, 28/23, 27/19, 22/17.

| 10 drones, shipped YAML | Success | Mission [s] | Computation per agent [ms] |
|---|---|---|---|
| AMSwarmX | 98.3 % (paper 98.3) | 11.59 (14.3) | 3.1-4.5 (1.9) |
| AMSwarmED | 98.3 % (paper 83.3) | 15.81 (21.5) | 44.0 (16.5) |

Computation per agent for AMSwarmX at 10-50 drones: 3.1, 3.7, 4.8, 4.3, 4.2 ms (shipped), 2.8, 3.0, 3.9, 4.6, 4.4 ms
(supplementary); paper 1.6-1.9 ms on 8 cores. The code reports the wall time of a step divided by the number of drones, so
it depends on the cores: here 2 CPUs of a machine with a load average between 8 and 47. These are not clean timings.

Criterion:

| | Shipped YAML (primary, decides) | Supplementary values (secondary) |
|---|---|---|
| A bundled trial | pass: positions identical, 12.300 s against 11.925 s (+3.1 %) | - |
| B success within 10 points | fails at 50 drones (-11.7) | fails at 40 drones (-13.3, p = 0.085) |
| C mission within 15 % | fails at every size (-19 to -25 %) | pass, within 3 % at every size |
| D AMSwarmED worse | missions 1.36 times longer, but the same success rate: fails (10 drones only) | not run |
| E ratio of computation time >= 10 | 10 to 14 at 10 drones, depending on which AMSwarmX run is taken (44.0 against 3.1-4.5 ms, different machine load): borderline, not a clean measurement | not run |

Output of the default demo:

```
[demo] parameters of the supplementary PDF (information only):
[demo] suppl_amswarmx_bookstore_10: 30 trials in 264 s
[demo] suppl_amswarmx_room_10: 30 trials in 270 s
[demo] suppl_amswarmx N=10: success 59/60 = 98.3 %, mission 14.38 s, comp/agent 3.72 ms | paper (both rooms) 98.3 %, 14.3 s, 2.0 ms
[demo] parameters as shipped in config_am_swarm.yaml:
[demo] reference: 1 trials in 13 s
[demo] reference trial (room.bt, 10 drones): start/goal max difference 0 m; mission 12.300 s (bundled 11.925); min inter-agent 0.2770 m (bundled 0.2656); comp/agent 5.61 ms (bundled 3.18): ok
[demo] amswarmx_bookstore_10: 30 trials in 254 s
[demo] amswarmx_room_10: 30 trials in 252 s
[demo] amswarmx N=10: success 59/60 = 98.3 %, mission 11.59 s, comp/agent 4.50 ms | paper (both rooms) 98.3 %, 14.3 s, 2.0 ms
[demo] RESULT: FAIL
```

## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/utiasDSL__AMSwarmX.git
cd utiasDSL__AMSwarmX
docker build -t osrr/utiasdsl__amswarmx:demo .
docker run --rm --network none osrr/utiasdsl__amswarmx:demo      # 6 to 18 min on 2 CPUs; prints FAIL (mission time), see above
```

These commands use our fork, where the default demo is the original one. In this branch the default demo is another one and
the original is `/demo/run_demo.sh shipped`; see the reviewer note.

All of Fig. 6 for AMSwarmX with the supplementary values (about 2.5 h on 2 busy CPUs; `<out>` must be writable by uid 1001):

```
docker run --rm --network none -v <out>:/out osrr/utiasdsl__amswarmx:demo \
  python3 /demo/benchmark.py --worlds bookstore room --trials 30 --drones 10 20 30 40 50 \
  --methods amswarmx --set weight_goal=50000 kappa=2 vel_max=1.73 --tag suppl_ --out /out
```

Without `--set` it uses the shipped YAML; `--methods amswarmed` runs the baseline. Each run leaves `trials.csv` and `node.log` in `<out>`.

## Limitations / notes

- Not run: AMSwarmED at 20-50 drones and AMSwarmED with the supplementary values. At 10 drones it took 92 minutes; the
  time grows with the number of drones, a rough estimate for 20-50 drones is well over a day on 2 CPUs. Add `--limit <seconds>`, because the
  default limit of 3500 s per map is too short for that. So the paper's claims against the baselines are not tested here beyond 10 drones.
- Would AMSwarmED reach the paper's 83 % and 21.5 s with the supplementary values? Not tested.
- LSC-Planner is another project (qwerty35/lsc_planner) and was not run.
- The gap in success rate at 40 drones (46 against 54 of 60) may be chance (p = 0.085). The paper's random trials may be different ones
  (is the released seed the paper's? not confirmed), and with 60 trials the rate is uncertain by several points.
- The supplementary PDF also gives a drone radius of 0.13 m. This agrees with the YAML: the planner uses 2 x 0.10 m + 0.07 m (`buffer`) = 0.27 m between two drones, that is 0.135 m each. The other values of the PDF (horizon, `weight_smoothness`, degree, thrust limits) are those of the YAML, so only three differ.
- The bundled reference has the same start and goal positions but a mission 0.375 s shorter; which settings produced it is not recorded.
- The flight experiments with Crazyflies need the hardware and were not attempted.
- When several trials are run, the authors' code writes its files to `data/<map>/ours/...`; without those folders they are lost silently.

## Reviewer note (2026-12-24)

Everything below was repeated on a second machine (Docker, 2 CPUs of a shared host, load average 7 to 20), at the same commit, which is still the HEAD of the repository (now `learnsyslab/AMSwarmX`).

- **Default demo of the replication:** same successes and mission times to the last printed digit (59/60 and 14.38 s with the PDF's values, 59/60 and 11.59 s with the YAML, reference trial 12.300 s), and `RESULT: FAIL` again, because of the mission times with the shipped YAML. The criterion fixed before the first run stays failed.
- **Supplementary values, 60 trials per size:**

| Drones | Success, paper | first machine | second machine | Mission [s], paper | first | second |
|---|---|---|---|---|---|---|
| 10 | 59 | 59 | 59 | 14.36 | 14.38 | 14.38 |
| 20 | 60 | 60 | 60 | 16.46 | 16.36 | 16.36 |
| 30 | 53 | 51 | 51 | 16.64 | 16.73 | 16.73 |
| 40 | 54 | 46 | 46 | 17.19 | 17.39 | 17.39 |
| 50 | 41 | 39 | 41 | 18.47 | 17.91 | 18.01 |

- The results at 50 drones differ slightly between the two machines (two more successes in the room map); the cause was not looked for.
- **Paper values:** the column of the paper is a second, independent reading of Fig. 6 from the images in the arXiv source (centres of the markers against the grid lines; one pixel is 0.09 s and 0.36 % success). It agrees with the first reading within 0.1 s. For the computation time it gives 1.9, 1.7, 1.7, 1.6, 1.6 ms, slightly less than first noted (2.0 to 1.7), corrected above.
- **Computation time per agent on the second machine:** 1.2, 1.5, 1.5, 1.6, 1.8 ms for 10 to 50 drones with 2 CPUs, the same order as the paper. This depends on the machine and its load.
- **Success at 40 drones:** 46 against 54 of 60, Fisher's exact test p = 0.085. The other sizes give p of 0.79 or more.
- **Parameters:** the PDF (page 2) gives w_g = 50000, kappa = 2 and v = 1.73 m/s; the YAML has 5000, 10 and 1.5, and no earlier version of the YAML in the git history has the PDF's values.
- **Crash at the start, unmodified sources:** valgrind with 50 drones reports a jump on an uninitialised value at `run_am_swarm.cpp:697` and then a read of address 0 at line 725, where the program ends. In plain starts the node died in 40 of 40 with 50 drones (both maps), in 10 of 10 with 40 drones in the bookstore and in 0 of 10 in the room, and in 0 of 10 with 10 and with 30 drones in the room. So here it was the same at every start of one setting, while on the first machine it varied; it depends on what is in the memory. The code at HEAD is unchanged.
- **Idle thread:** `top` shows one thread of the unmodified node at 99.7 % CPU while the others use 3 %.
- **Result files:** with `trials: 2` and no folder `data/room/ours/amswarmX`, both trials succeed and no file is written, without a message; with the folder there are three files per trial.
- **AMSwarmED** was not repeated.
- **Default demo of the pull request, chosen after these results were known:** the bundled reference trial, and the PDF's values at 10 drones against Fig. 6 with the limits of B and C. The original demo is kept as `run_demo.sh shipped`. Its output, built from a fresh clone of the branch:

```
[demo] Fig. 6 with weight_goal, kappa and vel_max of the supplementary PDF:
[demo] reference: 1 trials in 6 s
[demo] reference trial (room.bt, 10 drones): start/goal max difference 0 m; mission 12.300 s (bundled 11.925); min inter-agent 0.2770 m (bundled 0.2656); comp/agent 1.91 ms (bundled 3.18): ok
[demo] suppl_amswarmx_bookstore_10: 30 trials in 93 s
[demo] suppl_amswarmx_room_10: 30 trials in 86 s
[demo] suppl_amswarmx N=10: success 59/60 = 98.3 %, mission 14.38 s, comp/agent 1.22 ms | paper (both rooms) 98.3 %, 14.3 s, 1.9 ms
[demo] RESULT: PASS
```
