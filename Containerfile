# Test image for the Chief team. Builds the workflow smoke runner, then runs
# python3 test_harness.py as a non-root user. Local only: never pushed.
FROM docker.io/library/rust:1.100-slim-bookworm AS smoke
WORKDIR /src
COPY tools/rhai-smoke/Cargo.toml tools/rhai-smoke/Cargo.lock ./
COPY tools/rhai-smoke/src ./src
RUN cargo build --release --locked

FROM docker.io/library/python:3.12-slim-bookworm
ARG GITLEAKS_VERSION=8.30.1
ARG GITLEAKS_SHA256=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates curl \
 && curl -sSfL -o /tmp/gl.tgz "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz" \
 && echo "${GITLEAKS_SHA256}  /tmp/gl.tgz" | sha256sum -c - \
 && tar -xzf /tmp/gl.tgz -C /usr/local/bin gitleaks \
 && rm /tmp/gl.tgz \
 && apt-get purge -y curl && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*
COPY requirements-dev.txt /tmp/requirements-dev.txt
RUN pip install --no-cache-dir -r /tmp/requirements-dev.txt
RUN useradd --create-home --uid 10001 runner
COPY --from=smoke /src/target/release/rhai-smoke /usr/local/bin/rhai-smoke
WORKDIR /home/runner/repo
COPY --chown=runner:runner . .
USER runner
ENV RHAI_SMOKE=/usr/local/bin/rhai-smoke \
    REQUIRE_RHAI_SMOKE=1 \
    REQUIRE_GITLEAKS=1 \
    PYTHONDONTWRITEBYTECODE=1
CMD ["python3", "test_harness.py"]
