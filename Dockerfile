# One container serves the website and the API.
FROM node:22-slim AS website
WORKDIR /site
COPY Frontend/package*.json ./
RUN npm ci
COPY Frontend/ ./
# An empty address makes the website call the server it was loaded from.
RUN VITE_API_BASE_URL= npm run build

FROM python:3.12-slim
RUN useradd --create-home --uid 1000 app
WORKDIR /home/app/Backend
COPY Backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=app Backend/ ./
COPY --from=website --chown=app /site/dist ../Frontend/dist
RUN chown app /home/app/Backend
# Python's own files come without their compiled versions, and a free server would compile them again at every start.
RUN python -m compileall -q -j 0 /usr/local/lib/python3.12 . || true
USER app
RUN python -c "from app.recommender.semantic import download_model; download_model()"
ENV APP_ENV=production PORT=7860
EXPOSE 7860
# JWT_SECRET_KEY must be set by the host. Without DATABASE_URL, accounts live in a temporary SQLite file.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port $PORT"]
