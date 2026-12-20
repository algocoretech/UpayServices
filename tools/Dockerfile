FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --system --gid 10001 appuser \
    && useradd --system --uid 10001 --gid appuser --create-home appuser

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY . /app

# Persistent uploaded tool storage must be mounted outside the app source tree
VOLUME ["/var/lib/upayservices/tools_storage"]

RUN mkdir -p /app/staticfiles /var/lib/upayservices/tools_storage \
    && DJANGO_DEBUG=True TOOLS_USE_SQLITE=True python manage.py collectstatic --noinput \
    && chown -R appuser:appuser /app/staticfiles /var/lib/upayservices/tools_storage

USER appuser

EXPOSE 8001

CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8001", "--workers", "3", "--timeout", "60"]
