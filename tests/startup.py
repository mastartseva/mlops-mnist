"""One host-side HTTP attempt per fresh container. Requires Docker."""
import json
import subprocess
import sys
import time
from urllib.request import urlopen


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


image = sys.argv[1]
for trial in range(int(sys.argv[2]) if len(sys.argv) > 2 else 5):
    cid = docker("create", "--read-only", "-p", "127.0.0.1::8080", image)
    try:
        docker("start", cid)
        start = time.monotonic()
        address = docker("port", cid, "8080/tcp")
        sent = time.monotonic() - start
        with urlopen(f"http://{address}/v2/health/ready", timeout=10) as response:
            assert response.status == 200 and json.load(response)["ready"] is True
        print(f"{trial+1}: request {sent:.3f}s, ready {time.monotonic()-start:.3f}s", flush=True)
    finally:
        docker("rm", "-f", cid)
