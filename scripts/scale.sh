#!/bin/bash
set -euo pipefail
kubectl top pods
kubectl get hpa
kubectl exec -i deployment/inference -- python -c '
import sys,time,urllib.request as u,concurrent.futures as cf
data=sys.stdin.buffer.read()
end=time.monotonic()+90
def worker(i):
    while time.monotonic()<end:
        with u.urlopen(u.Request("http://inference:8080/v2/models/digits/infer",data,{"Content-Type":"application/json"}),timeout=10) as r:
            r.read()
with cf.ThreadPoolExecutor(4) as pool:
    list(pool.map(worker,range(4)))' <requests/infer.json &
pid=$!
kubectl wait --for=jsonpath='{.status.readyReplicas}'=3 deployment/inference --timeout=120s
kubectl get hpa,pods
kubectl top pods
wait "$pid"
