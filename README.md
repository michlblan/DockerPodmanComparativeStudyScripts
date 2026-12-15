# Docker and Podman: A Comparative Study – scripts and data

This repository contains the test application and measurement scripts for the
study *Docker and Podman: A Comparative Study*.

## Files

- `app.py`, `Dockerfile`, `requirements.txt` – test application (FastAPI, single
  Uvicorn worker) and its container image
- `benchmark_start.py` – E1: container startup time
- `benchmark_resources.py` – E2: container CPU and memory usage (one run);
  `run_e2.py` runs all E2 repetitions in randomized blocks
- `run_e3.py` – E3: throughput and latency at 10, 50 and 200 VUs
- `load_e2.js`, `load_e3.js` – Grafana k6 load scripts

## Usage

1. Build the image as `experiment-api:1` and load it into Docker,
   rootful Podman and rootless Podman.
2. Run the scripts from the repository root; results are written to
   `results/`. Rootful configurations are started with `sudo`.

## Measured data

The raw data are available in the
[DataRelease](https://github.com/michlblan/DockerPodmanComparativeStudyScripts/releases/tag/DataRelease)
release.
