FROM python:3.11-slim

RUN pip install --no-cache-dir "kafka-python>=2.0.2"

WORKDIR /app
COPY clickstream_producer.py .

CMD ["python", "-u", "clickstream_producer.py"]
