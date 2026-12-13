from fastapi import FastAPI
import hashlib

app = FastAPI()

@app.get("/health")
def health():
	return {"status": "ok"}

@app.get("/compute")
def compute():
	data =  b"docker-podman-test"
	for i in range(100000):
		data = hashlib.sha256(data).digest()
	return {"result": data.hex()}
