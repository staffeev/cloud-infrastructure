FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY mcp_servers /app/mcp_servers
COPY data /app/data
ENV PYTHONUNBUFFERED=1
