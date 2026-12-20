import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

PATH = Path(os.getenv("MODEL_PATH", "models/mnist-12.onnx"))
URL = "https://huggingface.co/onnxmodelzoo/mnist-12/resolve/1cd752f4a3d818fa215aa621c78b8a10a4a1a3a5/mnist-12.onnx"
SHA = "5c688690f8bacf667d4c2074af5ad0646ca328d7ab03eccf944a65b320171bdd"


def checked(data):
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("model checksum mismatch")
    return data


def download():
    if PATH.exists() and hashlib.sha256(PATH.read_bytes()).hexdigest() == SHA:
        return
    with urlopen(URL, timeout=40) as response:
        data = checked(response.read(26144))
    with NamedTemporaryFile(dir=PATH.parent, delete_on_close=False) as f:
        f.write(data)
        f.close()
        os.chmod(f.name, 0o644)
        os.replace(f.name, PATH)


def load():
    import numpy as np
    import onnx
    from onnx.reference import ReferenceEvaluator

    graph = onnx.load_model_from_string(checked(PATH.read_bytes()))
    onnx.checker.check_model(graph, full_check=True)
    engine = ReferenceEvaluator(graph)

    def meta(tensor):
        t = tensor.type.tensor_type
        if t.elem_type != onnx.TensorProto.FLOAT:
            raise ValueError("expected FP32")
        return dict(name=tensor.name, datatype="FP32", shape=[d.dim_value for d in t.shape.dim])

    x, y = meta(graph.graph.input[0]), meta(graph.graph.output[0])
    result = engine.run(None, {x["name"]: np.zeros(x["shape"], np.float32)})[0]
    if list(result.shape) != y["shape"] or not np.isfinite(result).all():
        raise ValueError("invalid warmup")
    return engine, x, y


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["download"]:
        download()
    print(load()[1:])
