# PortSwarm: single-container deployment (Hugging Face Spaces, Render, etc.)
# Stage 1 builds the React frontend; stage 2 runs FastAPI, which serves both
# the API/WebSocket and the built frontend on one port.

FROM node:20-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
# Hugging Face Spaces runs containers as user 1000
RUN useradd -m -u 1000 user
USER user
ENV PATH="/home/user/.local/bin:$PATH" \
    PYTHONUNBUFFERED=1
WORKDIR /home/user/app

COPY --chown=user requirements.txt ./
RUN pip install --no-cache-dir --user -r requirements.txt

COPY --chown=user portswarm/ ./portswarm/
COPY --chown=user results/ ./results/
COPY --chown=user --from=frontend /frontend/dist ./frontend/dist

# Record the demo replays at build time (deterministic, a few seconds) so they
# don't need to live in git: story mode and the MAS-vs-FCFS comparison view.
RUN python -c "\
from portswarm.server.replay import record_replay; \
record_replay('portswarm/experiments/demo_story.yaml', strategy='mas'); \
record_replay('portswarm/experiments/e2_crane_failure.yaml', strategy='mas'); \
record_replay('portswarm/experiments/e2_crane_failure.yaml', strategy='fcfs')"

EXPOSE 7860
CMD ["sh", "-c", "uvicorn portswarm.server.api:app --host 0.0.0.0 --port ${PORT:-7860}"]
