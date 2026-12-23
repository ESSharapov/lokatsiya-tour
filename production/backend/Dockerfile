FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY data ./data
ENV PYTHONPATH=/app
CMD ["sh","-c","python -m app.import_data && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
