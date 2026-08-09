# FastAPI service, containerised and shipped by CI

A working REST API packaged the way a production service should be packaged, with the
pipeline that builds, tests and publishes it on every push.

This repository exists to be read. Every claim below is something you can verify by
cloning it and running two commands.

## The part that matters

Two Dockerfiles build the same application.

| | Base image | Dev dependencies | Runs as | Size |
|---|---|---|---|---|
| `Dockerfile.naive` | `python:3.12` | installed | root | **1.27 GB** |
| `Dockerfile` | `python:3.12-slim` | excluded | `appuser` (uid 10001) | **249 MB** |

Same API, same behaviour, **80% smaller** and no longer running as root. That gap is
almost entirely four decisions:

1. **A slim base.** The full CPython image carries a compiler toolchain and a build
   environment that a running service never touches.
2. **A build stage that is thrown away.** Dependencies are compiled into a virtualenv in
   the builder stage; only the finished virtualenv is copied into the runtime stage.
3. **Dependencies split from dev dependencies.** `pytest` and `httpx` belong in CI, not in
   the image you deploy.
4. **A `.dockerignore` that means it.** No `.git`, no `__pycache__`, no local database, no
   tests in the shipped image.

## Running it

```bash
docker build -t orders-api .
docker run -p 8000:8000 -e SECRET_KEY="$(python -c 'import secrets;print(secrets.token_urlsafe(48))')" orders-api
```

Then open http://localhost:8000/docs.

With PostgreSQL instead of SQLite:

```bash
cp .env.example .env      # set SECRET_KEY
docker compose up --build
```

## The health check is real

The image declares a `HEALTHCHECK`, so Docker knows the difference between a process that
is running and a process that is serving:

```
$ docker ps
IMAGE              STATUS                    PORTS
orders-api:after   Up 19 seconds (healthy)   0.0.0.0:8000->8000/tcp
```

Without it, a container that has crashed internally still reports as up, and an orchestrator
keeps routing traffic to it. This is the single most common thing missing from a first
Dockerfile.

## The pipeline

`.github/workflows/ci.yml` runs on every push and pull request to `main`:

```
test  ->  build and push image
```

- **test** installs `requirements-dev.txt` and runs the suite. 26 tests.
- **build and push image** only starts if the tests passed, logs in to GitHub Container
  Registry with the token GitHub already provides, builds the multi-stage image with
  BuildKit layer caching, and pushes it tagged `latest`.

No secrets are stored in the repository. `GITHUB_TOKEN` is issued per-run and scoped by the
`permissions:` block to exactly `packages: write`.

## State lives outside the code

The runtime image runs as a non-root user, which means the application cannot write to its
own source tree. That is deliberate. SQLite writes to `/data`, declared as a volume, so
state is something you mount rather than something that quietly accumulates inside a
container layer and disappears on the next deploy.

## Layout

```
app/                    the FastAPI application
tests/                  26 tests, run in CI
Dockerfile              multi-stage, slim, non-root, health-checked
Dockerfile.naive        the "before" image, kept so the difference is measurable
docker-compose.yml      API plus PostgreSQL, with a dependency health gate
.github/workflows/ci.yml
```

## Why this repository exists

I containerise and automate deployment for other people's projects. Rather than describe
that, this is the work itself: a real service, a real pipeline, and a measurable result you
can check yourself.

Ibrahim Gul Butt
