# The demo as a service: the page, the desk, and the live model if a key is present.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

# The gate is installed from the framework repository, not vendored: the demo's claim is
# that it imports the published gate. Pinned to the commit that added InvariantModel.axes.
ARG FRAMEWORK_SHA=5f75faa
RUN pip install --no-cache-dir \
        "gated-predicate-spaces @ https://github.com/blackalbino01/Gated-Predicate-Spaces/archive/${FRAMEWORK_SHA}.tar.gz"

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY demo ./demo
COPY transcripts ./transcripts
COPY docs ./docs

EXPOSE 8000
CMD ["python", "-m", "demo.web.server", "--host", "0.0.0.0"]
