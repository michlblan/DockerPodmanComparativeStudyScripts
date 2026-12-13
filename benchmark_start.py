import subprocess
import time
import csv
import random
from datetime import datetime
from urllib.request import urlopen

IMAGE = "experiment-api:1"
URL = "http://127.0.0.1:18080/health"

def measure(config):
	if config == "docker":
		cmd = ["sudo", "docker"]
	elif config == "podman_rootful":
		cmd = ["sudo", "podman"]
	else:
		cmd = ["podman"]
	
	name  = "benchmark-api"

	run = cmd + [
		"run", "-d",
		"--name", name,
		"--cpus=2",
		"--memory=1g",
		"-p", "127.0.0.1:18080:8000"
	]

	if config == "podman_rootless":
		run += ["--network=pasta"]

	run.append(IMAGE)

	start = time.perf_counter()

	try:
		subprocess.run(run, check=True, stdout=subprocess.DEVNULL)

		while True:
			try:
				response = urlopen(URL, timeout=0.5)
				if response.status == 200:
					elapsed = time.perf_counter() - start
					return elapsed * 1000
			except Exception:
				pass

			if time.perf_counter() - start > 30:
				raise TimeoutError("Container startup timeout")

			time.sleep(0.01)
	finally:
		subprocess.run(cmd + ["rm", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


configs = ["docker", "podman_rootless", "podman_rootful"]

phase = input("Phase (warmup/pilot/full): ")

if phase == "warmup":
	repetitions = 5
elif phase == "pilot":
	repetitions = 10
elif phase == "full":
	repetitions = 100
else:
	raise ValueError("Invalid phase")

filename = "results/" + phase + "_start.csv"

with open(filename, "w", newline = "") as file:
	writer = csv.writer(file)
	writer.writerow(["config", "repetition", "timestamp", "start_ms"])

	for i in range(1, repetitions +1):
		order = configs.copy()
		random.shuffle(order)

		for config in order:
			print (phase, i, config, flush=True)

			try:
				result = measure(config)
			except Exception as error:
				print ("Error:", error)
				result = ""

			writer.writerow([config, i , datetime.now().isoformat(), result])
			file.flush()
			time.sleep(5)
print("Finished:", filename)
