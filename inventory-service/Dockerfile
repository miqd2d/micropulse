FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    iproute2 \
    iputils-ping \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN pip install --no-cache-dir requests psutil

COPY app.py .
COPY start.sh .
RUN chmod +x start.sh

CMD ["./start.sh"]
