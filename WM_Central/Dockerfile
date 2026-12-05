FROM python:3.10-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends openssl && rm -rf /var/lib/apt/lists/*
# self-signed certificate made at build time, so no key is kept in the repo
RUN openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -days 365 -subj "/CN=WM"
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY WM_Central/ .
RUN mkdir -p /app/data
ENTRYPOINT ["python", "-u", "WM_Central.py"]
