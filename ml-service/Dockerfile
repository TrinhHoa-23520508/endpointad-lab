# Build context = thư mục gốc repo (docker-compose.yml: context ".", dockerfile ml-service/Dockerfile).
# PYTHON_VERSION phải trùng Python lúc huấn luyện artifact (manifest.libs.python): pickle sklearn/xgboost
# cần đúng phiên bản thư viện trong pipeline/requirements.txt (xgboost 3.4.x chỉ có cho Python >= 3.12).
ARG PYTHON_VERSION=3.12
FROM python:${PYTHON_VERSION}-slim

ARG TORCH_VERSION=2.15.0
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/srv:/srv/ml-service \
    ARTIFACT_DIR=/artifacts

# libgomp1: OpenMP runtime cho xgboost/scikit-learn trên image slim.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv

# torch bản CPU trước, để requirements của pipeline không kéo bản CUDA từ PyPI.
RUN pip install --index-url https://download.pytorch.org/whl/cpu "torch==${TORCH_VERSION}"

COPY pipeline/requirements.txt pipeline/requirements.txt
COPY ml-service/requirements.txt ml-service/requirements.txt
# xgboost trên Linux kéo theo nvidia-nccl (~200 MB); xgboost-cpu cùng phiên bản, cùng module `xgboost`.
RUN sed -E 's/^xgboost==/xgboost-cpu==/' pipeline/requirements.txt > /tmp/requirements-pipeline.txt \
    && pip install -r /tmp/requirements-pipeline.txt -r ml-service/requirements.txt \
    && python -c "import sklearn, xgboost, torch; print(sklearn.__version__, xgboost.__version__, torch.__version__)" \
    && rm /tmp/requirements-pipeline.txt

COPY pipeline/ pipeline/
COPY ml-service/app/ ml-service/app/

# Lô nhỏ (≤ 500) chạy nhanh hơn với ít luồng; mặc định theo số lõi của VM Docker làm p95 vượt 200 ms (NFR-PERF-002).
ENV OMP_NUM_THREADS=2 \
    MKL_NUM_THREADS=2 \
    OPENBLAS_NUM_THREADS=2

RUN useradd --system --uid 10001 --no-create-home mlsvc
USER mlsvc

WORKDIR /srv/ml-service
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=30 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health',timeout=3).status==200 else 1)"
# Một worker: bộ đệm chuỗi theo host nằm trong bộ nhớ tiến trình.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
