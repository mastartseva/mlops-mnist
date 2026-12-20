import json
import math
import os
import platform
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

url = os.getenv("URL", "http://127.0.0.1:8080")
path = url + "/v2/models/" + os.getenv("MODEL_NAME", "mnist") + "/infer"
payload = Path("requests/infer.json").read_bytes()
count = int(os.getenv("COUNT", "500"))


def send(_):
    start = time.perf_counter()
    try:
        with urlopen(Request(path, payload, {"Content-Type": "application/json"}), timeout=10) as r:
            values = json.load(r)["outputs"][0]["data"]
            success = len(values) == 10 and values.index(max(values)) == 1
    except Exception:
        success = False
    return (time.perf_counter() - start) * 1000, success


print("# Нагрузка на POST infer\n")
print(platform.platform(), "Python", platform.python_version(), "CPU", os.cpu_count(),
      os.getenv("SERVER", ""), "\n")
print("После 10 прогревочных запросов. Новый HTTP-запрос с отдельным соединением, "
      "замкнутый цикл без пауз. Время в мс включает чтение и проверку ответа. "
      "Перцентили по ближайшему верхнему рангу. RPS учитывает все попытки.\n")
print("|Потоки|N|Секунды|RPS|Среднее|Медиана|p95|p99|Ошибки %|")
print("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for i in range(10):
    assert send(i)[1]
for workers in (1, 4, 8, 16):
    with ThreadPoolExecutor(workers) as pool:
        start = time.perf_counter()
        rows = list(pool.map(send, range(count)))
        duration = time.perf_counter() - start
    times = sorted(t for t, _ in rows)
    stats = [duration, count/duration, statistics.mean(times), statistics.median(times),
             *(times[math.ceil(count*p)-1] for p in (.95, .99)),
             100*sum(not ok for _, ok in rows)/count]
    print(f"|{workers}|{count}|" + "|".join(f"{v:.2f}" for v in stats) + "|", flush=True)
