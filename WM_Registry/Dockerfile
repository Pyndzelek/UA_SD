FROM python:3.10-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends openssl && rm -rf /var/lib/apt/lists/*
# self-signed certificate made at build time, so no key is kept in the repo
RUN openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -days 365 -subj "/CN=WM"
RUN pip install fastapi==0.162.5 uvicorn==0.54.0
COPY WM_Registry/ .
RUN mkdir -p /app/data
ENTRYPOINT ["python", "-u", "WM_Registry.py"]
