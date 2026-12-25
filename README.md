# MNIST · MLOps HW1 и HW2

CPU-сервис для одной картинки 28×28. [Оригинал FP32](https://huggingface.co/onnxmodelzoo/mnist-12) зафиксирован в `app/model.py` по ревизии и SHA-256. В комплекте неизменённый файл и лицензия по метаданным Hugging Face. При старте выполняются проверка суммы, полная проверка графа и пробный запуск [ReferenceEvaluator](https://onnx.ai/onnx/api/reference.html). Uvicorn запускает FastAPI напрямую на порту 8080. Загрузка и прогрев модели завершаются до приёма запросов. При ошибке запуска процесс завершается.

## HW1 · из корня проекта

| Образ Linux AMD64 | Тип | Имя модели | Порт |
|---|---|---|---|
| ghcr.io/mastartseva/mlops-mnist:1.0.4 | rest | mnist | 8080 |

Версия сервиса 1.0.4, версия модели 12. Для запуска опубликованной сборки используйте `docker run --rm --platform linux/amd64 -p 127.0.0.1:8080:8080 ghcr.io/mastartseva/mlops-mnist:1.0.4`.

Локальный запуск без контейнера

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.model
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

Альтернативный запуск в Docker на свободном порту 8080, включая локальную сборку на Apple Silicon.

```bash
export R=ghcr.io/mastartseva/mlops-mnist
docker build -t $R:1.0.4 .
docker run --rm -d --name digits-api --cpus=4 --memory=2g -p 127.0.0.1:8080:8080 $R:1.0.4
docker image inspect -f '{{.Size}}' $R:1.0.4
docker exec digits-api pip list
```

В другом терминале после старта выполните проверки. Для клиента достаточно стандартной библиотеки Python 3.

```bash
curl -fsS localhost:8080/v2
curl -fsS localhost:8080/v2/models/mnist/versions/12
curl -fsS localhost:8080/v2/models/mnist/infer -H 'Content-Type: application/json' --data-binary @requests/infer.json
python3 tests/api.py
python3 scripts/load.py
# Для Docker проверьте время до готовности при пяти холодных стартах
python3 tests/startup.py ghcr.io/mastartseva/mlops-mnist:1.0.4
# Для Docker после теста
docker stop digits-api
```

[REST OIP](https://github.com/kserve/open-inference-protocol/blob/main/specification/protocol/inference_rest.md) принимает Input3 FP32 [1,1,28,28] в плоском или вложенном виде. Для распознавания используйте белую цифру на чёрном фоне, интенсивности 0–1. Ответ Plus214_Output_0 FP32 [1,10] содержит логиты. Индекс максимума для примера равен 1. Запрос с id получает тот же id. Некорректный ввод даёт 400, неизвестная версия или модель 404, ошибка чтения признака 503. Проверки live и ready возвращают HTTP 200 с JSON. Сервер использует MODEL_NAME и MODEL_PATH с умолчаниями mnist и models/mnist-12.onnx.

Отсутствующее поле outputs, пустой список и null возвращают все выходы. Схема запроса доступна в /openapi.json. При переполнении на экстремальных входах FP32 бесконечности заменяются границами FP32, а NaN заменяется нулём. В таких случаях результат классификации ненадёжен.

## Публикация

[Actions](https://github.com/mastartseva/mlops-mnist/actions) запускается при push кода в main или вручную через Run workflow. PR проходит проверки без публикации. После тестов Linux AMD64 workflow публикует новый тег через [GITHUB_TOKEN](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry). Для нового релиза задайте новые номера в workflow, Dockerfile и app/main.py. Для первой публикации проверьте Packages → mlops-mnist → Package settings → Change visibility → Public. Анонимная проверка на Mac с Docker Desktop:

```bash
cfg=$(mktemp -d)
for v in 1.0.4; do
  docker --config "$cfg" manifest inspect ghcr.io/mastartseva/mlops-mnist:$v
done
```

## HW2 · автопроверка

Из корня проекта в Linux с kubectl и отдельным тестовым кластером запустите подходящий для машины файл. Программа создаёт временный namespace из k8s/. Флаг -no-upload исключает отправку и учёт попытки. Бинарные файлы курса в репозиторий не входят.

```bash
./hw2-linux-arm64 -manifests -no-upload
# Либо для x86-64
./hw2-linux-amd64 -manifests -no-upload
```

Архитектура программы проверки и архитектура узла, на котором выполняется модель, могут различаться. Обе программы проверены на одном ARM64-кластере. В корневом check.yaml сохранены логиты этого кластера. В [варианте для AMD64](reports/check-amd64.yaml) расчёт сделан через опубликованный Linux AMD64 образ 1.0.0 на Mac под эмуляцией. На другом CPU порядок суммирования FP32 может отличаться. Перед запуском на новом кластере сверьте ожидаемые значения с независимым расчётом ONNX в целевом окружении. Для узла AMD64 в отдельной копии проекта можно начать с `cp reports/check-amd64.yaml check.yaml`.

Для отдельного тестового namespace k8s/secret.yaml содержит общедоступное демонстрационное значение для пустого Redis. У него нет доступа к внешним системам. Для самостоятельного развёртывания используйте scripts/deploy.sh в чистом namespace. Он создаёт случайный пароль и не применяет демонстрационный Secret. Не применяйте тестовый secret.yaml поверх своего пароля.

## HW2 · отдельный одноузловой Kind

Нужны Docker, kubectl, kind, openssl и доступ к Hugging Face. Используйте один терминал с отдельным KUBECONFIG. Для [Kind](https://kind.sigs.k8s.io/docs/user/quick-start/) на ARM соберите исходные версии HW2 из коммита 9086368 командой `for v in 1.0.0 1.1.0; do git archive 9086368 | docker build --build-arg VERSION=$v -t ghcr.io/mastartseva/mlops-mnist:$v -; done` в Git-клоне. На AMD64 с публичным GHCR пропустите цикл загрузки. Нужен StorageClass по умолчанию. RWO позволяет нескольким Pod читать том на одном узле.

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

verify.sh обращается из Pod к http://inference:8080, проверяет сохранность файла после удаления Pod, меняет образ 1.0.0 → 1.1.0 и выполняет rollout undo. Затем меняет в Redis признак полярности сканера invert с 0 на 1. При 1 перед запуском графа пиксели преобразуются в 1−x. Один JSON даёт классы 1 и 4. Скрипт восстанавливает 0. База тестовая, после перезапуска Redis отсутствующий ключ означает 0. [HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) использует 60% от CPU request 100m, диапазон 2–3. scale.sh генерирует нагрузку 90 секунд и ждёт третью готовую реплику. Для уменьшения числа реплик задано окно стабилизации 30 секунд. Фактическое время зависит от поступления метрик.

Удаление только созданного демо-кластера вместе с тестовыми данными:

```bash
kind delete cluster --name mnist-demo
unset KUBECONFIG
```

## Сдача

Передайте ссылку на репозиторий, тег ghcr.io/mastartseva/mlops-mnist:1.0.4, каталог k8s, scripts/deploy.sh, requests/infer.json и [отчёт о нагрузке](reports/load-1.0.4.md). Для демонстрации бонусов используйте verify.sh и scale.sh. Для HW2 нужны check.yaml, requests/infer.json и все файлы k8s/. [Аудит](reports/acceptance.md) отделяет локальные результаты от проверки преподавателем.
