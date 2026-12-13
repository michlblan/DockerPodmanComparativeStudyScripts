
import subprocess
import time
import csv
import os
from pathlib import Path
from urllib.request import urlopen

IMAGE = "experiment-api:1"
NAME = "e2-test"
URL = "http://127.0.0.1:18080/health"

CONFIGS = {
    "docker": ["sudo", "docker"],
    "podman_rootless": ["podman"],
    "podman_rootful": ["sudo", "podman"]
}


def execute(cmd):
    return subprocess.check_output(
        cmd,
        text=True
    ).strip()


def get_cgroup(cmd):
    pid = execute(
        cmd + ["inspect", "-f", "{{.State.Pid}}", NAME]
    )

    content = Path("/proc", pid, "cgroup").read_text()

    for line in content.splitlines():
        if line.startswith("0::"):
            return Path("/sys/fs/cgroup" + line[3:])

    raise RuntimeError("Cgroup v2 not found")


def cpu_usage(cgroup):
    text = (cgroup / "cpu.stat").read_text()

    for line in text.splitlines():
        key, value = line.split()

        if key == "usage_usec":
            return int(value)

    raise RuntimeError("CPU usage not found")


def sample(cgroup, config, phase, writer):
    previous_cpu = cpu_usage(cgroup)
    previous_time = time.monotonic()

    for second in range(1, 61):
        time.sleep(1)

        current_time = time.monotonic()
        current_cpu = cpu_usage(cgroup)

        memory = int(
            (cgroup / "memory.current").read_text()
        )

        elapsed = current_time - previous_time

        cpu_percent = (
            (current_cpu - previous_cpu)
            / (elapsed * 10000)
        )

        writer.writerow([
            config,
            phase,
            second,
	    time.time_ns(),
            round(cpu_percent, 2),
            round(memory / 1048576, 2)
        ])

        previous_cpu = current_cpu
        previous_time = current_time


def measure(config):
    cmd = CONFIGS[config]

    run = cmd + [
        "run", "-d",
        "--name", NAME,
        "--cpus=2",
        "--memory=1g",
        "-p", "127.0.0.1:18080:8000"
    ]

    if config == "podman_rootless":
        run.append("--network=pasta")

    run.append(IMAGE)

    execute(run)

    try:
        ready = False

        for attempt in range(100):
            try:
                with urlopen(URL, timeout=1) as response:
                    if response.status == 200:
                        ready = True
                        break
            except Exception:
                time.sleep(0.2)

        if not ready:
            raise RuntimeError("Application not ready")

        cgroup = get_cgroup(cmd)

        os.makedirs("results", exist_ok=True)

        filename = "results/e2_" + config + ".csv"

        with open(filename, "w", newline="") as file:
            writer = csv.writer(file)

            writer.writerow([
                "config",
                "phase",
                "second",
		"timestamp_ns",
                "cpu_percent",
                "memory_mib"
            ])

            print("Measuring idle phase...", flush=True)

            sample(cgroup, config, "idle", writer)
            file.flush()

            print("Measuring load phase...", flush=True)

            with open("results/e2_k6.log", "w") as log:
                process = subprocess.Popen(
                    ["k6", "run", "load_e2.js"],
                    stdout=log,
                    stderr=subprocess.STDOUT
                )

                try:
                    time.sleep(10)

                    if process.poll() is not None:
                        raise RuntimeError(
                            "k6 stopped before load sampling"
                        )

                    sample(cgroup, config, "load", writer)
                    file.flush()

                    process.wait(timeout=45)

                    if process.returncode != 0:
                        raise RuntimeError(
                            "k6 failed; see results/e2_k6.log"
                        )

                finally:
                    if process.poll() is None:
                        process.terminate()
                        process.wait()

        print("Saved:", filename, flush=True)

    finally:
        subprocess.run(
            cmd + ["rm", "-f", NAME],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )


if __name__ == "__main__":
    config = input(
        "Config (docker/podman_rootless/podman_rootful): "
    ).strip()

    if config not in CONFIGS:
        raise ValueError("Invalid configuration")

    measure(config)
