FROM python:3.14-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt && pip check
COPY models models
COPY app app
ARG VERSION=1.0.0
ENV SERVICE_VERSION=$VERSION OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
USER 10001
EXPOSE 8080
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8080","--no-access-log"]
