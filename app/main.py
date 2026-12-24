import json
import os
import socket
from contextlib import asynccontextmanager

import numpy as np
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from .model import load

NAME = os.getenv("MODEL_NAME", "mnist")
SERVICE_VERSION = os.getenv("SERVICE_VERSION", "1.0.3")
VERSION = "12"
BASE = "/v2/models/{name}"
V = BASE + "/versions/{version}"


@asynccontextmanager
async def lifespan(app):
    app.state.model = load()
    yield
    app.state.model = None


app = FastAPI(lifespan=lifespan)


@app.exception_handler(HTTPException)
async def error(request, exc):
    return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code)


@app.exception_handler(Exception)
async def unexpected(request, exc):
    return JSONResponse({"error": "Internal server error"}, status_code=500)


def resolve(name, version):
    if name != NAME or version != VERSION:
        raise HTTPException(404, "Unknown model or version")
    if not getattr(app.state, "model", None):
        raise HTTPException(503, "Not ready")
    return app.state.model


@app.get("/v2")
async def server():
    return dict(name="mnist-onnx", version=SERVICE_VERSION, extensions=[])


@app.get("/v2/health/live")
async def live():
    return {"live": True}


@app.get("/v2/health/ready")
async def ready():
    resolve(NAME, VERSION)
    return {"ready": True}


@app.get(BASE + "/ready")
@app.get(V + "/ready")
async def model_ready(name: str, version: str = VERSION):
    resolve(name, version)
    return {"name": name, "ready": True}


@app.get(BASE)
@app.get(V)
async def metadata(name: str, version: str = VERSION):
    _, x, y = resolve(name, version)
    return dict(name=name, versions=[VERSION], platform="onnx_onnxv1", inputs=[x], outputs=[y])


def inverted():
    if "REDIS_HOST" not in os.environ:
        return False
    # RESP bulk strings, one authenticated read per image.
    password = os.environ["REDIS_PASSWORD"].encode()
    auth = b"*2\r\n$4\r\nAUTH\r\n$%d\r\n%s\r\n" % (len(password), password)
    with socket.create_connection((os.environ["REDIS_HOST"], 6379), timeout=2) as s:
        with s.makefile("rb") as f:
            s.sendall(auth + b"*2\r\n$3\r\nGET\r\n$6\r\ninvert\r\n")
            if f.readline() == b"+OK\r\n":
                size = f.readline()
                if size == b"$-1\r\n":
                    return False
                if size == b"$1\r\n":
                    value = f.readline()
                    if value in (b"0\r\n", b"1\r\n"):
                        return value.startswith(b"1")
    raise OSError("Invalid feature")


def require(ok):
    if not ok:
        raise ValueError()


def reject_constant(value):
    raise ValueError(value)


def predict(raw, model):
    engine, x, y = model
    try:
        body = json.loads(raw, parse_constant=reject_constant)
        tensor, = body["inputs"]
        output, = body.get("outputs", [{"name": y["name"]}])
        require(output["name"] == y["name"])
        for obj in (body, tensor, output):
            params = obj.get("parameters", {})
            require(isinstance(params, dict) and all(type(v) in (str, int, bool, float)
                                                     for v in params.values()))
        if "id" in body:
            require(isinstance(body["id"], str))
            body["id"].encode()
        require(all(tensor[k] == x[k] for k in x))
        require(all(type(d) is int for d in tensor["shape"]))
        data = np.asarray(tensor["data"], dtype=object)
        require(list(data.shape) in (x["shape"], [int(np.prod(x["shape"]))]))
        require(all(type(v) in (float, int) for v in data.flat))
        with np.errstate(over="ignore"):
            a = data.astype(np.float32).reshape(x["shape"])
        require(np.isfinite(a).all())
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
        raise HTTPException(400, "Invalid inference request") from None
    try:
        if inverted():
            a = 1 - a
    except (OSError, KeyError):
        raise HTTPException(503, "Feature unavailable") from None
    with np.errstate(all="ignore"):
        scores = engine.run(None, {x["name"]: a})[0]
    require_finite = np.isfinite(scores).all()
    if not require_finite:
        raise HTTPException(400, "FP32 overflow")
    result = dict(model_name=NAME, model_version=VERSION,
                  outputs=[dict(y, data=scores.flatten().tolist())])
    if "id" in body:
        result["id"] = body["id"]
    return result


@app.post(BASE + "/infer")
@app.post(V + "/infer")
async def infer(request: Request, name: str, version: str = VERSION):
    return await run_in_threadpool(predict, await request.body(), resolve(name, version))
