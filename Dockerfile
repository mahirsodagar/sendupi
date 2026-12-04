FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5000

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py logo.jpg start.sh ./
COPY static ./static
COPY views ./views

RUN adduser --disabled-password --gecos "" app && chown -R app /app
USER app

EXPOSE 5000
HEALTHCHECK CMD python -c "import urllib.request,os; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/healthz')"

CMD ["./start.sh"]
