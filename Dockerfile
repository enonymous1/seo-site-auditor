FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY seo_auditor ./seo_auditor
COPY docs ./docs
RUN pip install --no-cache-dir .

RUN useradd --create-home auditor && mkdir -p /data && chown auditor /data
USER auditor
ENV SEO_AUDITOR_DB=/data/seo-auditor.sqlite3
EXPOSE 8765
CMD ["seo-auditor", "serve", "--host", "0.0.0.0", "--port", "8765", "--db", "/data/seo-auditor.sqlite3"]
