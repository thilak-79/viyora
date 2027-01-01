# Build from the repository root, because the API reads files in data/ at runtime:
#   docker build -f backend/Dockerfile -t viyora-api .
# The root .dockerignore is an allowlist: only files named there can be copied below.
FROM python:3.12-slim AS base
WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 8000

# Local development only, migrates its own database: add `--target local` to the build command.
FROM base AS local
COPY backend/ .
COPY data/ /srv/data/
CMD ["sh","-c","alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1"]

# Default image for hosting. Runs the preflight and never migrates; an operator does that separately.
# APP_ENV is a default, so a directly started Uvicorn is checked too. An explicit override still wins.
FROM base AS hosted
ENV APP_ENV=deployment
COPY backend/app/ app/
# The preflight reads the newest revision from these. alembic/env.py is left out: nothing here can migrate.
COPY backend/alembic.ini .
COPY backend/alembic/versions/ alembic/versions/
COPY backend/scripts/check_deployment.py backend/scripts/start_deployment.py scripts/
COPY data/manifests/source_opportunity_map.json /srv/data/manifests/
COPY data/osm_kandy_*.csv data/osm_kandy_*.meta.json /srv/data/
CMD ["python","-m","scripts.start_deployment"]
