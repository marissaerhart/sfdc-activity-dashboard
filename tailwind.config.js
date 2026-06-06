# Render Blueprint — deploys the FastAPI backend.
#
# To use:
#   1. Push this repo to GitHub
#   2. In Render: New → Blueprint → connect your GitHub repo
#   3. Render reads this file and creates the service automatically
#   4. After the service is created, go to its Environment settings and add:
#        DATABASE_URL = <your Neon connection string>
#        CORS_ORIGINS = <your Netlify URL, e.g. https://your-site.netlify.app>
#
# The free tier sleeps after 15 minutes of inactivity. First request after
# sleep takes ~30 seconds to wake. For production use, upgrade to a paid
# tier or use a different host (Railway, Fly.io, etc.).

services:
  - type: web
    name: sfdc-activity-api
    runtime: python
    rootDir: backend
    plan: free
    buildCommand: pip install -e .
    startCommand: |
      python -c "from app.db.session import get_engine; from app.db.models import Base; Base.metadata.create_all(get_engine())" && \
      python -m app.ingestion.seed_if_empty && \
      uvicorn app.main:app --host 0.0.0.0 --port $PORT
    healthCheckPath: /health
    envVars:
      - key: PYTHON_VERSION
        value: "3.11"
      - key: DATABASE_URL
        sync: false   # you'll set this manually in the Render dashboard
      - key: CORS_ORIGINS
        sync: false   # you'll set this manually too
      - key: LOG_LEVEL
        value: INFO
