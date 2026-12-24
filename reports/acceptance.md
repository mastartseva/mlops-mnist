# Автопроверка HW2 · 23 декабря 2026

Обе программы курса завершили локальную проверку с результатом **13/13**. Официальная попытка не использована. Запуск с флагами `-manifests -no-upload`, без передачи результатов в S3. Проверено в отдельных временных namespace одноузлового кластера Kind на Apple Silicon с Metrics Server. Проверяющие файлы и kubeconfig в репозиторий не входят.

|Проверка|[hw2-linux-arm64](hw2-arm64.json)|[hw2-linux-amd64](hw2-amd64.json)|
|---|---|---|
|Deployment и ресурсы|PASS 2/2|PASS 2/2|
|Service, DNS, inference|PASS 2/2|PASS 2/2|
|Пробы и восстановление|PASS 2/2|PASS 2/2|
|PVC и Job|PASS 2/2|PASS 2/2|
|ConfigMap|PASS 2/2|PASS 2/2|
|Обновление и откат|PASS 1/1|PASS 1/1|
|Redis и Secret|PASS 1/1|PASS 1/1|
|HPA|PASS 1/1|PASS 1/1|

Исходный check.yaml был отклонён из-за неизвестного поля bonuses. В проверенном варианте используются updateImage, hpa и db с именем выхода и полными векторами логитов. Для чистого namespace добавлены тестовый Secret и ожидание файла на PVC. Окно стабилизации при уменьшении числа реплик составляет 30 секунд.

Оба запуска использовали локальные образы ARM64 версий 1.0.0 и 1.1.0. Файл [check-amd64.yaml](check-amd64.yaml) содержит отдельно рассчитанные значения для опубликованного AMD64-образа. Полная проверка в нативном AMD64-кластере не проводилась. Логиты FP32 зависят от CPU, поэтому при смене окружения может потребоваться пересчёт эталонов бонуса БД.

# HW1 · 1.0.3

Команда запуска — Uvicorn на 0.0.0.0:8080. [Замеры готовности и нагрузки](load-1.0.3.md). Внешняя проверка курса для этой версии пока не подтверждена.

# Архив · повторная проверка HW1 · 23 декабря 2026

Предыдущая сборка **ghcr.io/mastartseva/mlops-mnist:1.0.2**, rest, mnist, 8080. [GitHub Actions](https://github.com/mastartseva/mlops-mnist/actions/runs/51306378066) проверил и опубликовал сборку 034442a. Digest индекса `sha256:998f99274cefade531785697a2e79056259c25714a90cec41193b768329e9e81`.

| Проверка | Результат | Статус |
|---|---|---|
| Первый запрос с хоста, tests/startup.py | Linux AMD64 в CI 3/3, локальная ARM64 5/5, скачанная AMD64 на Mac 10/10. Один запрос без повторов через 15–24 мс после docker start на скачанной сборке, HTTP 200 через 609–649 мс | PASS |
| GHCR и размер | Анонимный crane pull, проверены суммы слоёв и конфигурации, 88 550 416 байт для AMD64 | PASS |
| API и валидация | tests/api.py, JSON health, metadata, модель 12, id, ошибки, 64 случайных запроса в 8 потоков | PASS |
| Инференс | 120 случайных тензоров в 12 потоков, логиты совпали с прямым ReferenceEvaluator при atol и rtol 0,0001 | PASS |
| Зависимости | [Пакеты AMD64](runtime-1.0.2.txt), pip list --not-required показал FastAPI, ONNX, Uvicorn и pip. В финальный образ из сборочной стадии скопирован только исполняемый файл открытия порта | PASS |
| Нагрузка | [Прогретый ARM64](load-1.0.2.md), 2 000 запросов без ошибок | PASS |
| Внешняя проверка курса и SBOM | Требуется повторный запуск преподавателем | NOT TESTED |

На 1.0.0 удалось воспроизвести отказ TCP до готовности модели. В 1.0.2 app/listen.c открывает сокет до запуска Python. Uvicorn отвечает после проверки графа и прогрева. Точный момент обращения внешнего скрипта неизвестен. Ниже сохранены исходные результаты для прежних тегов HW2.

# Аудит HW1 и HW2 · 20 декабря 2026

[Успешная сборка и публикация](https://github.com/mastartseva/mlops-mnist/actions/runs/50669955552) для коммита 597113d. Проверки HW2 выполнены в отдельном одноузловом Kind v1.36.1 на Mac с локально собранными ARM64-образами. В GHCR опубликован Linux AMD64. PASS относится к указанной проверке.

|Требование|Компонент и проверка|Фактический результат|Статус|
|---|---|---|---|
|Публичная FP32 модель|app/model.py, python -m app.model|26 143 байта, SHA-256 совпал с LFS, full_check и прогрев ReferenceEvaluator успешны|PASS|
|HTTP OIP, версии, id|app/main.py, tests/api.py|Проверены live, ready, metadata, infer с версией и без. Input3 [1,1,28,28] → Plus214_Output_0 [1,10], класс 1|PASS|
|Fuzzing и ошибки|tests/api.py в CI и локально|64 случайных тензора в 8 потоков, плоские и вложенные. Проверены 400 и 404 для неверного JSON, полей, типа, формы, длины и имён|PASS|
|Загрузка и готовность|lifespan, docker run с MODEL_PATH=/etc/hosts|При несовпадении SHA сервер завершился до ready. Валидная модель прошла прогрев|PASS|
|Зависимости и CPU|Dockerfile, requirements.txt, reports/runtime.txt, pip check|Нарушений зависимостей pip не выявил. FastAPI, Uvicorn, ONNX и их зависимости, включая NumPy. pip из базового образа|PASS|
|Проверка SBOM преподавателем|Внешняя система|Правила для транзитивных зависимостей требуют сверки|NOT TESTED|
|Docker менее 1 ГБ|docker image inspect и tests/api.py|ARM64 88 514 259 байт по inspect, AMD64 88 544 941 байт в CI. API обоих тегов проверен в CI|PASS|
|Поставка и публичный Registry|.github/workflows/release.yml, crane pull с пустым DOCKER_CONFIG|Оба AMD64 тега доступны анонимно. Слои и конфиг по 88 542 083 байта на версию по манифестам GHCR|PASS|
|Нагрузка|scripts/load.py, reports/load.md|2 000 запросов, 0 ошибок, 350,88 RPS при четырёх потоках|PASS|
|Deployment и ресурсы|k8s/api.yaml, kubectl rollout status, top pods|Две готовые реплики inference до нагрузки. На каждую запрос 100m и 128Mi, предел 1 CPU и 512Mi|PASS|
|ClusterIP|scripts/verify.sh из Pod|По DNS inference:8080 получены metadata и результат POST|PASS|
|ConfigMap|k8s/storage.yaml, tests/api.py через port-forward|Имя digits, путь /data/mnist.onnx. Полный набор API-тестов прошёл|PASS|
|PVC и Job|kubectl get pvc,job, /proc/mounts, sha256sum, verify.sh|Bound 64Mi, Job Complete 1/1 за 9 с. На всех трёх Pod под нагрузкой /data ro и одинаковая верная сумма. После замены Pod inode 70122, mtime и размер сохранились|PASS|
|Readiness и liveness|k8s/api.yaml, kubectl get pods и HTTP-пробы|Обе реплики Ready, 0 рестартов при проверке. Отказ старта отдельно проверен в Docker|PASS|
|Обновление и откат|scripts/verify.sh|Metadata digits 1.0.0 → 1.1.0 → 1.0.0. После переключения Service потребовалась повторная проверка версии|PASS|
|HPA по CPU|k8s/hpa.yaml, scripts/scale.sh, kubectl top pods|Metrics Server v0.8.1. С двух до трёх Ready, HPA показал 792% при цели 60%. CPU 765m, 865m и 748m|PASS|
|База признаков и Secret|k8s/db.yaml, scripts/deploy.sh и verify.sh|Redis с паролем из inference-db. Для одного JSON изменение invert 0 → 1 дало класс 1 → 4, ключ возвращён в 0|PASS|
Отчёт о зависимостях охватывает Python-пакеты контейнера. Redis работает в отдельном Pod. Нагрузочный тест не измеряет длительную стабильность. При обновлении Kubernetes возможна краткая выдача предыдущей версии до обновления сетевых маршрутов. Автоматический тест ожидает целевую версию с ограничением числа попыток.
