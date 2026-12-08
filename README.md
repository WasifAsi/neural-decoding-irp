# neural-decoding-irp

Code for the individual research project (IRP):
**Diagnosing and Reducing Harmful Cross-Session Neural Adaptation Under Incomplete Calibration**

Author: Wasif Asi Mohamed Akram — BSc (Hons) AI & Data Science, IIT / Robert Gordon University
Supervisor: Mr. Fouzul Hassan

## Data

Public macaque motor-cortex centre-out reaching recordings (Miller lab):
- Chewie CO 2016 (development + primary)
- Mihili CO 2014 (replication)

The `.mat` files (MATLAB v7.3 / HDF5) are **not** stored in this repo.
Copy `configs/paths.example.yaml` to `configs/paths.local.yaml` and set `data_root` to your local dataset folder.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
pip install -e .
pytest
```

## Layout

| Folder | What goes there |
|---|---|
| `src/irp/` | Library code: data, calib, model, adapters, score, restrict, drift, planner, simulate, evaluate |
| `configs/` | One YAML per experiment |
| `scripts/` | Entry points that run experiments |
| `tests/` | Small checks for each module |
| `notebooks/` | Exploration only — never the source of reported results |
| `results/` | One folder per run (not tracked by git) |

## Rules

1. Make the linear/regression pipeline work fully before any deep learning.
2. Every run saves its config next to its results; never overwrite a run.
3. Frozen hyperparameters and tests are recorded in `FROZEN.md` with a date.
