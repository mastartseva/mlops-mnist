"""Measure time to readiness, then send one inference request. Requires Docker."""
import json
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


image = sys.argv[1]
for trial in range(int(sys.argv[2]) if len(sys.argv) > 2 else 5):
    cid = docker("create", "--read-only", "-p", "127.0.0.1::8080", image)
    try:
        docker("start", cid)
        start = time.monotonic()
        address = docker("port", cid, "8080/tcp")
        url = f"http://{address}/v2"
        while True:
            try:
                with urlopen(url + "/health/ready", timeout=2) as response:
                    assert json.load(response)["ready"] is True
                break
            except OSError:
                if time.monotonic() - start > 10:
                    raise
                time.sleep(0.025)
        ready = time.monotonic()
        request = Request(url + "/models/mnist/infer", Path("requests/infer.json").read_bytes(),
                          {"Content-Type": "application/json"})
        with urlopen(request, timeout=2) as response:
            scores = json.load(response)["outputs"][0]["data"]
            assert len(scores) == 10 and scores.index(max(scores)) == 1
        print(f"{trial+1}: ready {ready-start:.3f}s, infer {time.monotonic()-ready:.3f}s")
    finally:
        docker("rm", "-f", cid)
