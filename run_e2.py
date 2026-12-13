
import csv
import random
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

CONFIGS = [
    "docker",
    "podman_rootless",
    "podman_rootful"
]

mode = input("Mode (test/full): ").strip()

if mode not in ("test", "full"):
    raise ValueError("Choose test or full")

repetitions = 1 if mode == "test" else 30

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
folder = Path("results") / ("e2_" + mode + "_" + stamp)
folder.mkdir(parents=True)

with (folder / "summary.csv").open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow([
        "config", "repetition", "status",
        "samples", "http_failed"
    ])

    for i in range(1, repetitions + 1):
        order = CONFIGS.copy()
        random.shuffle(order)

        for config in order:
            print("Running:", i, config, flush=True)

            subprocess.run(["sudo", "-v"], check=True)

            src = Path("results/e2_" + config + ".csv")
            k6log = Path("results/e2_k6.log")

            # Keep previous trial results separately
            if src.exists():
                shutil.copy2(
                    src, folder / (config + "_previous.csv")
                ) if i == 1 else None

            log = folder / (config + "_" + str(i) + ".log")

            with log.open("w") as output:
                result = subprocess.run(
                    [sys.executable, "benchmark_resources.py"],
                    input=config + "\n",
                    text=True,
                    stdout=output,
                    stderr=subprocess.STDOUT
                )

            destination = folder / (
                config + "_" + str(i) + ".csv"
            )

            samples = 0
            valid = False

            if src.exists() and result.returncode == 0:
                shutil.copy2(src, destination)

                with destination.open() as datafile:
                    rows = list(csv.DictReader(datafile))

                samples = len(rows)
                valid = (
                    samples == 120
                    and sum(r["phase"] == "idle" for r in rows) == 60
                    and sum(r["phase"] == "load" for r in rows) == 60
                    and all(
                        r["cpu_percent"] and r["memory_mib"]
                        for r in rows
                    )
                )

            failed = "unknown"

            if k6log.exists() and result.returncode == 0:
                target = folder / (
                    config + "_" + str(i) + "_k6.log"
                )
                shutil.copy2(k6log, target)
                text = target.read_text(errors="replace")
                match = re.search(
                    r"http_req_failed[^\n]*?(\d+\.\d+)%",
                    text
                )
                if match:
                    failed = match.group(1) + "%"

            status = (
                "OK" if valid and failed == "0.00%"
                else "CHECK"
            )

            writer.writerow([
                config, i, status, samples, failed
            ])
            f.flush()

            print(status, samples, failed, flush=True)

print("Finished. Results:", folder)
