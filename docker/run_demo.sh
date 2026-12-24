#!/bin/bash
# run_demo.sh           default demo: the bundled reference trial (YAML as shipped), then the
#                       parameters of AMSwarmX_Supplementary.pdf at 10 drones against Fig. 6
#                       (60 trials). Chosen after the results were known.
# run_demo.sh shipped   the demo fixed before the first run: the same comparison with the YAML
#                       as shipped. It prints FAIL, because the missions are about 19 % shorter.
OUT="${OUT_DIR:-$(mktemp -d)}"
COMMON=(--reference --judge --worlds bookstore room --drones 10 --trials 30
        --methods amswarmx --out "$OUT")
if [ "${1:-}" = shipped ]; then
  echo "[demo] parameters as shipped in config_am_swarm.yaml:"
  exec python3 /demo/benchmark.py "${COMMON[@]}"
fi
echo "[demo] Fig. 6 with weight_goal, kappa and vel_max of the supplementary PDF:"
exec python3 /demo/benchmark.py "${COMMON[@]}" --tag suppl_ \
  --set weight_goal=50000 kappa=2 vel_max=1.73
