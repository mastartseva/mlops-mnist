import json
import math
import os
import random
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from urllib.error import HTTPError

url = os.getenv("URL", "http://127.0.0.1:8080") + "/v2"
base = "/models/" + os.getenv("MODEL_NAME", "mnist")


def call(path, body=None, status=200):
    if body is not None and not isinstance(body, bytes):
        body = json.dumps(body).encode()
    try:
        with urlopen(Request(url + path, body, {"Content-Type": "application/json"}), timeout=20) as r:
            assert r.status == status
            return json.loads(r.read() or b"{}")
    except HTTPError as e:
        assert e.code == status and json.load(e)["error"], (path, e.code)


service = call("")["version"]
assert service == os.getenv("EXPECT", service)
legacy = service in ("1.0.0", "1.1.0")
updated = not legacy and service not in ("1.0.1", "1.0.2", "1.0.3")
version = service if legacy else "12"
meta = call(base)
x, = meta["inputs"]
y, = meta["outputs"]
assert meta["name"] == base.split("/")[-1] and meta["versions"] == [version]
assert x == dict(name="Input3", datatype="FP32", shape=[1, 1, 28, 28])
assert y == dict(name="Plus214_Output_0", datatype="FP32", shape=[1, 10])
live = call("/health/live")
ready = call("/health/ready")
if not legacy:
    assert live == {"live": True}
    assert ready["ready"] is True
    if updated:
        assert ready["live"] is True
    assert meta["platform"] == "onnx_onnxv1"
sample = json.load(open("requests/infer.json"))
for path in (base, base + "/versions/" + version):
    assert call(path) == meta
    model_ready = call(path + "/ready")
    if not legacy:
        assert model_ready == {"name": meta["name"], "ready": True}
    result = call(path + "/infer", sample if legacy else dict(sample, parameters={"scale": 0.5}))
    scores = result["outputs"][0]["data"]
    assert scores.index(max(scores)) == 1 and result["id"] == "digit"
    assert result["model_version"] == version
for path in ("/models/unknown", base + "/versions/no"):
    call(path, status=404)
    call(path + "/ready", status=404)
    call(path + "/infer", sample, 404)
n = math.prod(x["shape"])
valid = dict(x, data=[0] * n)
for bad in (b"{", {}, b"null", [], {"inputs": []},
            {"inputs": [x]}, dict(sample, id=1), dict(sample, outputs=[{}]),
            sample if legacy else dict(sample, parameters=[]), dict(sample, inputs=[valid, valid])):
    call(base + "/infer", bad, 400)
for patch in (dict(shape=[n]), dict(shape=[True, 1, 28, 28]), dict(name="other"),
              dict(datatype="INT32"), *(dict(data=d) for d in
              ([1], [1]*(n+1), [None]*n, ["1"]*n, [True]*n, [float("nan")]*n, [1e99]*n))):
    call(base + "/infer", dict(inputs=[dict(valid, **patch)]), 400)


if updated:
    with urlopen(url.removesuffix("/v2") + "/openapi.json") as response:
        paths = json.load(response)["paths"]
    for path in ("/v2/models/{name}/infer", "/v2/models/{name}/versions/{version}/infer"):
        post = paths[path]["post"]
        schema = post["requestBody"]["content"]["application/json"]["schema"]
        assert schema["required"] == ["inputs"]
        assert {"400", "404", "503"} <= post["responses"].keys()
    for outputs in ([], None):
        assert call(base + "/infer", dict(sample, outputs=outputs)) == result
    for outputs in ({}, False, ""):
        call(base + "/infer", dict(sample, outputs=outputs), 400)
    for value in (1e38, -1e38, 3.4028234663852886e38):
        reply = call(base + "/infer", dict(inputs=[dict(x, data=[value] * n)]))
        assert all(map(math.isfinite, reply["outputs"][0]["data"]))


def fuzz(seed, limit=100):
    rng = random.Random(seed)
    data = [rng.uniform(-limit, limit) for _ in range(n)]
    if seed % 2:
        for d in reversed(x["shape"][1:]):
            data = [data[i:i+d] for i in range(0, len(data), d)]
    body = dict(id=str(seed), inputs=[dict(x, data=data)], outputs=[dict(name=y["name"])])
    r = call(base + "/infer", body)
    assert r["id"] == str(seed)
    out, = r["outputs"]
    values = out.pop("data")
    assert out == y and len(values) == math.prod(y["shape"]) and all(map(math.isfinite, values))
    return values


with ThreadPoolExecutor(8) as pool:
    values = list(pool.map(fuzz, range(64)))
assert values[0] == fuzz(0) and values[0] != values[1]
print(service, "OK: health, metadata, infer, errors, 64 random requests / 8 threads")

if updated:
    for seed in range(200):
        fuzz(seed, 3.4028234663852886e38)
    print("200 random full-range FP32 requests OK")
