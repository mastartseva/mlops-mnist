FROM alpine:3.22 AS launcher
RUN apk add --no-cache gcc musl-dev
COPY app/listen.c /tmp/listen.c
RUN cc -static -Os -s -Wall -Werror -o /listen /tmp/listen.c

FROM python:3.14-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt && pip check
COPY models models
COPY app app
ARG VERSION=1.0.2
ENV SERVICE_VERSION=$VERSION OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
COPY --from=launcher /listen /usr/local/bin/listen
USER 10001
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=3 CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8080/v2/health/ready', timeout=2).close()"]
CMD ["/usr/local/bin/listen"]
