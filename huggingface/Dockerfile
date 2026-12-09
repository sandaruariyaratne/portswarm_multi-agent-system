# Hugging Face Space build file.
# Upload this file and huggingface/README.md to a Docker Space. At build time it
# pulls the latest PortSwarm code from GitHub and builds it with the repo's own
# Dockerfile steps. To deploy new commits: Space Settings -> "Factory rebuild".

FROM alpine/git AS source
RUN git clone --depth 1 https://github.com/sandaruariyaratne/portswarm_multi-agent-system.git /src

FROM node:20-slim AS frontend
WORKDIR /frontend
COPY --from=source /src/frontend/ ./
RUN npm ci && npm run build

FROM python:3.12-slim
RUN useradd -m -u 1000 user
USER user
ENV PATH="/home/user/.local/bin:$PATH" \
    PYTHONUNBUFFERED=1
WORKDIR /home/user/app

COPY --chown=user --from=source /src/requirements.txt ./
RUN pip install --no-cache-dir --user -r requirements.txt

COPY --chown=user --from=source /src/portswarm/ ./portswarm/
COPY --chown=user --from=source /src/results/ ./results/
COPY --chown=user --from=frontend /frontend/dist ./frontend/dist

RUN python -c "\
from portswarm.server.replay import record_replay; \
record_replay('portswarm/experiments/demo_story.yaml', strategy='mas'); \
record_replay('portswarm/experiments/e2_crane_failure.yaml', strategy='mas'); \
record_replay('portswarm/experiments/e2_crane_failure.yaml', strategy='fcfs')"

EXPOSE 7860
CMD ["uvicorn", "portswarm.server.api:app", "--host", "0.0.0.0", "--port", "7860"]
