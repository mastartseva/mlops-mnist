#!/bin/bash
set -euo pipefail
if ! kubectl get secret inference-db >/dev/null 2>&1; then
  openssl rand -hex 24 | tr -d '\n' | kubectl create secret generic inference-db --from-file=REDIS_PASSWORD=/dev/stdin
fi
kubectl apply -f k8s/storage.yaml -f k8s/db.yaml
kubectl wait --for=condition=complete job/model-download --timeout=240s
kubectl rollout status deployment/features --timeout=180s
kubectl apply -f k8s/api.yaml
kubectl rollout status deployment/inference --timeout=180s
kubectl apply -f k8s/hpa.yaml
