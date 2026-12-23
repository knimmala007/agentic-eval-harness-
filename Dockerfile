FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

COPY tasks ./tasks
# Runs the offline heuristic agent by default. The live agent needs the host's Ollama
# server (the container has none); point it there and override the command:
#   docker run -e AGEVAL_OLLAMA_URL=http://host.docker.internal:11434 img --agent ollama
ENTRYPOINT ["ageval"]
CMD ["--agent", "heuristic"]
