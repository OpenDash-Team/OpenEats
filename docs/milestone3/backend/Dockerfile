FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app/ ./backend/
COPY backend/sample-data/ ./sample-data/
RUN mkdir -p /app/data && chown 1000:1000 /app/data
USER 1000:1000
EXPOSE 8000
CMD ["uvicorn", "backend.main:main", "--host", "0.0.0.0", "--port", "8000"]
