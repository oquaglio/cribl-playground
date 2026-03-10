FROM python:3.12-slim

WORKDIR /demo

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Scripts are bind-mounted at runtime (see docker-compose.yml)
# This image is just the runtime environment.

CMD ["tail", "-f", "/dev/null"]
