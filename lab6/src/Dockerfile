FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py metrics_exporter.py ./
COPY templates ./templates
EXPOSE 8080 9187
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
