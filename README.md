# H6 Core — Executor Branch

This branch is a deliberately reduced H6-only working tree for Autoresearch.

- Repository: `HUX3273/glial-bicyc`
- Branch: `executor/h6-autoresearch`
- Frozen code anchor: `e7b2946509eefe699e0246096dbd840a49a40476`
- H6 arm: `H6-RESET` only
- Instantiated approach: `bicyc_lebt_apg`
- Frozen configuration: `FROZEN_H6_EFF` in `src/approach/glia61/config.py`

The tree retains the H6 training path and its framework dependencies, one immutable run-directory helper, the H6 runner, and the canonical metric implementation. Historical experiment reports, failed mechanism families, result dumps, literature downloads, and unrelated candidate implementations are intentionally excluded.

## Important evidence status

The historical claim that H6-RESET beats official BiCyc on all three paper-defined metrics at 200 epochs/task is **not yet canonically verified**. The former runner's summary used a diagonal-only A_inc and an unclipped forgetting calculation. This branch corrects the metric computation. Do not claim three-metric superiority until the original H6 and protocol-matched official B0 raw task-accuracy matrices for seeds 0/1/2 are re-evaluated with the same evaluator.

## Start

See [H6_CORE_PROTOCOL.md](H6_CORE_PROTOCOL.md) and [ENVIRONMENT.md](ENVIRONMENT.md). Do not start a candidate experiment before Gate 0 has verified source identity, frozen configuration, official B0 provenance, and canonical H6/B0 metrics.

## Clone and controlled start

```bash
git clone -b executor/h6-autoresearch https://github.com/HUX3273/glial-bicyc.git
cd glial-bicyc
conda activate jittor_env
export PYTHONPATH="$PWD/src:$PWD/fsccl61/pipeline"
PYTHONPATH=src python -m unittest discover -s tests -v
```

After Gate 0 is signed off, launch one authorized screening run (example only):

```bash
python fsccl74/run_h6_reset.py \
  --arm H6-RESET --seed 0 --gpu 0 --nepochs 10 \
  --run-root /absolute/path/to/h6_runs --tag gate0_screen
```

Do not launch the example command before Gate 0. For the formal matrix, follow the seed pairing and 10ep → 30ep → 200ep promotion rules in `H6_CORE_PROTOCOL.md`.
