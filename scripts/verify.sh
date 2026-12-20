#!/bin/bash
set -euo pipefail
version() {
  kubectl rollout status deployment/inference --timeout=150s
  for attempt in {1..10}; do
    if kubectl exec deployment/inference -- python -c "
import json,urllib.request as u
m=json.load(u.urlopen('http://inference:8080/v2/models/digits',timeout=3))
print(m['name'],m['versions'])
assert m['versions']==['$1'] and m['name']=='digits'"; then return 0; fi
    sleep 1
  done
  return 1
}
feature() {
  kubectl exec deployment/features -- sh -c 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli SET invert "$1"' sh "$1"
}
predict() {
  kubectl exec -i deployment/inference -- python -c '
import json,sys,urllib.request as u
r=json.load(u.urlopen(u.Request("http://inference:8080/v2/models/digits/infer",sys.stdin.buffer.read(),{"Content-Type":"application/json"}),timeout=5))
a=r["outputs"][0]["data"]
print(a.index(max(a)))' < requests/infer.json
}
stamp() {
  kubectl exec deployment/inference -- stat -c '%i %Y %s' /data/mnist.onnx
}
kubectl get pvc,job,svc,hpa,pods
version 1.0.0
before=$(stamp)
kubectl delete "$(kubectl get pods -l app=inference -o name | head -1)"
version 1.0.0
echo "$before -> $(stamp)"
test "$before" = "$(stamp)"
kubectl set image deployment/inference inference=ghcr.io/mastartseva/mlops-mnist:1.1.0
version 1.1.0
kubectl rollout undo deployment/inference
version 1.0.0
trap 'feature 0' EXIT
feature 0
a=$(predict)
feature 1
b=$(predict)
echo "invert 0 -> 1: class $a -> $b"
test "$a" = 1 && test "$b" = 4 || exit 1
