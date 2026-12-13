
import csv
import json
import random
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path
from urllib.request import urlopen

IMAGE = "experiment-api:1"
NAME = "e3-test"
URL = "http://127.0.0.1:18080/health"

CONFIGS = {
    "docker": ["sudo", "docker"],
    "podman_rootful": ["sudo", "podman"],
    "podman_rootless": ["podman"],
}

LEVELS = [10, 50, 200]

def cleanup(config):
    subprocess.run(
        CONFIGS[config] + ["rm", "-f", NAME],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

def start_container(config):
    cmd = CONFIGS[config] + [
        "run", "-d",
        "--name", NAME,
        "--cpus=2",
        "--memory=1g",
        "-p", "127.0.0.1:18080:8000",
    ]
    if config == "podman_rootless":
        cmd.append("--network=pasta")
    cmd.append(IMAGE)

    subprocess.run(cmd, check=True, capture_output=True, text=True)

    for _ in range(100):
        try:
            with urlopen(URL, timeout=1) as response:
                if response.status == 200:
                    return
        except Exception:
            time.sleep(0.2)

    raise RuntimeError("Application did not become ready")

def metric(data, name, field, default=None):
   return (
   data.get("metrics", {})
   .get(name, {})
   .get(field, default)
   )


def measure(folder, config, vus, repetition):
    prefix = f"{config}_{vus}vus_{repetition}"
    logpath = folder / f"{prefix}.log"
    jsonpath = folder / f"{prefix}.json"

    result = {
        "config": config,
        "vus": vus,
        "repetition": repetition,
        "status": "ERROR",
        "requests": "",
        "throughput_rps": "",
        "latency_avg_ms": "",
        "latency_p95_ms": "",
        "http_failed_rate": "",
        "interrupted_iterations": "",
        "elapsed_s": "",
        "error": "",
    }

    cleanup(config)
    try:
        start_container(config)

        cmd = [
            "k6", "run",
            "-e", f"VUS={vus}",
            "--summary-export", str(jsonpath),
            "load_e3.js",
        ]

        started = time.monotonic()
        with open(logpath, "w") as logfile:
            process = subprocess.run(
                cmd,
                stdout=logfile,
                stderr=subprocess.STDOUT,
                timeout=260,
            )
        result["elapsed_s"] = round(time.monotonic() - started, 2)

        if not jsonpath.exists():
            raise RuntimeError("Missing k6 JSON summary")

        data = json.loads(jsonpath.read_text())
        logtext = logpath.read_text(errors="replace")

        result["requests"] = metric(data, "http_reqs", "count")
        result["throughput_rps"] = metric(data, "http_reqs", "rate")
        result["latency_avg_ms"] = metric(data, "http_req_duration", "avg")
        result["latency_p95_ms"] = metric(data, "http_req_duration", "p(95)")
        result["http_failed_rate"] = metric(data, "http_req_failed", "value")

        match = re.search(
            r"(\d+)\s+interrupted iterations",
            logtext
        )
        if match:
            result["interrupted_iterations"] = int(match.group(1))

        valid = (
            process.returncode == 0
            and result["requests"] is not None
            and result["throughput_rps"] is not None
            and result["latency_p95_ms"] is not None
            and result["http_failed_rate"] is not None
            and result["interrupted_iterations"] == 0
            and result["http_failed_rate"] == 0
        )
        result["status"] = "OK" if valid else "CHECK"

    except Exception as exc:
        result["error"] = str(exc)
    finally:
        cleanup(config)

    return result

def main():
    mode = input("Mode (test/full): ").strip().lower()
    if mode not in ("test", "full"):
        raise ValueError("Choose test or full")

    repetitions = 1 if mode == "test" else 20
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    folder = Path("results") / f"e3_{mode}_{timestamp}"
    folder.mkdir(parents=True, exist_ok=True)

    columns = [
        "config", "vus", "repetition", "status",
        "requests", "throughput_rps", "latency_avg_ms",
        "latency_p95_ms", "http_failed_rate",
        "interrupted_iterations", "elapsed_s", "error",
    ]

    summary = folder / "summary.csv"

    with open(summary, "w", newline="") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=columns)
        writer.writeheader()

        for repetition in range(1, repetitions + 1):
            tasks = [
                (config, vus)
                for config in CONFIGS
                for vus in LEVELS
            ]
            random.shuffle(tasks)

            for config, vus in tasks:
                print(
                    f"Running: {repetition}/{repetitions} "
                    f"{config} {vus} VUs",
                    flush=True,
                )

                result = measure(folder, config, vus, repetition)
                writer.writerow(result)
                csvfile.flush()

                print(
                    result["status"],
                    "requests:", result["requests"],
                    "failed:", result["http_failed_rate"],
                    "interrupted:", result["interrupted_iterations"],
                    result["error"],
                    flush=True,
                )
                time.sleep(5)

    print("Finished. Results:", folder, flush=True)

if __name__ == "__main__":
    main()
