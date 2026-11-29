FROM python:3.12-slim
WORKDIR /app
# libgomp1: OpenMP runtime LightGBM needs; CPU-only torch keeps the image free of CUDA libraries
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --system app
COPY configs ./configs
USER app
EXPOSE 8000
CMD ["uvicorn", "onlyfinds.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
