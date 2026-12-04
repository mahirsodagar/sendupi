#!/usr/bin/env sh
# Development:  python main.py
# Production:   ./start.sh   (honours $PORT, defaults to 5000)
exec gunicorn main:app --bind "0.0.0.0:${PORT:-5000}" --workers "${WEB_CONCURRENCY:-2}" --log-file -
