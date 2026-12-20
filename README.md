# MNIST · MLOps HW1 и HW2

CPU-сервис для одной картинки 28×28. [Оригинал FP32](https://huggingface.co/onnxmodelzoo/mnist-12) зафиксирован в `app/model.py` по ревизии и SHA-256. В комплекте неизменённый файл и лицензия по метаданным Hugging Face. При старте выполняются проверка суммы, полная проверка графа и пробный запуск [ReferenceEvaluator](https://onnx.ai/onnx/api/reference.html). Если любой этап не прошёл, сервер не начинает принимать запросы.

## HW1 · из корня проекта

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.model
uvicorn app.main:app --port 8080
```

Альтернативный запуск в Docker на свободном порту 8080, включая локальную сборку на Apple Silicon.

```bash
export R=ghcr.io/mastartseva/mlops-mnist
for v in 1.0.0 1.1.0; do
  docker build --build-arg VERSION=$v -t $R:$v .
done
docker run --rm -d --name digits-api --cpus=4 --memory=2g -p 127.0.0.1:8080:8080 $R:1.0.0
docker image inspect -f '{{.Size}}' $R:1.0.0
docker exec digits-api pip list
```

В другом терминале после старта выполните проверки. Для клиента достаточно стандартной библиотеки Python 3.

```bash
curl -fsS localhost:8080/v2
curl -fsS localhost:8080/v2/models/mnist/versions/1.0.0
curl -fsS localhost:8080/v2/models/mnist/infer -H 'Content-Type: application/json' --data-binary @requests/infer.json
python3 tests/api.py
python3 scripts/load.py
# Для Docker после теста
docker stop digits-api
```

[REST OIP](https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md) принимает Input3 FP32 [1,1,28,28] в плоском или вложенном виде. Для распознавания используйте белую цифру на чёрном фоне, интенсивности 0–1. Ответ Plus214_Output_0 FP32 [1,10] содержит логиты. Индекс максимума для примера равен 1. Запрос с id получает тот же id. Некорректный ввод даёт 400, неизвестная версия или модель 404, ошибка чтения признака 503. Проверки live и ready возвращают HTTP 200 без тела. Сервер использует MODEL_NAME и MODEL_PATH с умолчаниями mnist и models/mnist-12.onnx.

## Публикация

[Actions](https://github.com/mastartseva/mlops-mnist/actions) запускается при push кода в main или вручную через Run workflow. PR проходит проверки без публикации. После тестов двух Linux AMD64 контейнеров workflow отправляет отсутствующие теги через [GITHUB_TOKEN](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry). Для нового релиза задайте новые номера в workflow и манифестах. Для первой публикации проверьте Packages → mlops-mnist → Package settings → Change visibility → Public. Анонимная проверка на Mac с Docker Desktop:

```bash
cfg=$(mktemp -d)
for v in 1.0.0 1.1.0; do
  docker --config "$cfg" manifest inspect ghcr.io/mastartseva/mlops-mnist:$v
done
```

## HW2 · отдельный одноузловой Kind

Нужны Docker, kubectl, kind, openssl и доступ к Hugging Face. Используйте один терминал с отдельным KUBECONFIG. Для [Kind](https://kind.sigs.k8s.io/docs/user/quick-start/) на ARM сначала соберите обе версии локально, как выше. На AMD64 с публичным GHCR пропустите цикл загрузки. Нужен StorageClass по умолчанию. RWO позволяет нескольким Pod читать том на одном узле.

```bash
export KUBECONFIG="$(mktemp -d)/config"
kind create cluster --name mnist-demo --kubeconfig "$KUBECONFIG"
export R=ghcr.io/mastartseva/mlops-mnist
for v in 1.0.0 1.1.0; do
  docker save --platform linux/arm64 $R:$v | docker exec -i mnist-demo-control-plane ctr -n k8s.io images import -
done
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/download/v0.8.1/components.yaml
kubectl -n kube-system patch deployment metrics-server --type=json -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
bash scripts/deploy.sh
kubectl get pvc,job,deploy,svc,po,hpa
kubectl logs job/model-download
kubectl describe deploy inference
kubectl get configmap inference-config -o yaml
kubectl get secret inference-db
```

Отключение проверки сертификата kubelet предназначено только для тестового Kind. Начинайте с deploy.sh. Он создаёт случайный пароль в Secret без записи в Git, запускает Redis и Job, ждёт готовности, затем применяет API и HPA. При повторном запуске завершённый Job сохраняется. Job проверяет SHA-256 до атомарной замены файла. Реплики читают /data/mnist.onnx с PVC только для чтения. После изменения ConfigMap перезапустите Deployment, а при смене пути предварительно пересоздайте Job.

```bash
kubectl port-forward svc/inference 18080:8080
# В другом терминале
URL=http://127.0.0.1:18080 MODEL_NAME=digits python3 tests/api.py
```

После Ctrl+C у port-forward вернитесь к терминалу с KUBECONFIG.

```bash
bash scripts/verify.sh
kubectl top pods
# Дождитесь CPU у обеих новых реплик и числового значения в kubectl get hpa
bash scripts/scale.sh
kubectl describe hpa inference
```

verify.sh обращается из Pod к http://inference:8080, проверяет сохранность файла после удаления Pod, меняет образ 1.0.0 → 1.1.0 и выполняет rollout undo. Затем меняет в Redis признак полярности сканера invert с 0 на 1. При 1 перед запуском графа пиксели преобразуются в 1−x. Один JSON даёт классы 1 и 4. Скрипт восстанавливает 0. База тестовая, после перезапуска Redis отсутствующий ключ означает 0. [HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) использует 60% от CPU request 100m, диапазон 2–3. scale.sh генерирует нагрузку 90 секунд и ждёт третью готовую реплику. Снижение числа реплик занимает несколько минут.

Удаление только созданного демо-кластера вместе с тестовыми данными:

```bash
kind delete cluster --name mnist-demo
unset KUBECONFIG
```

## Сдача

Передайте ссылку на репозиторий, тег ghcr.io/mastartseva/mlops-mnist:1.0.0, каталог k8s, scripts/deploy.sh, requests/infer.json и [отчёт о нагрузке](reports/load.md). Для демонстрации бонусов используйте verify.sh и scale.sh. Сверьте **все поля check.yaml** с шаблоном курса перед автопроверкой. Исходная схема и точное определение бонуса БД недоступны. [Аудит](reports/acceptance.md) отделяет локальные результаты от проверки преподавателем.
