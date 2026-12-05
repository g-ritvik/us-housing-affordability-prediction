FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1

COPY requirements-docker.txt .
RUN pip install --no-cache-dir -r requirements-docker.txt

COPY src/ ./src/
COPY artifacts/ridge_housing_affordability.joblib ./artifacts/ridge_housing_affordability.joblib

CMD ["python", "-m", "src.models.predict_test"]
