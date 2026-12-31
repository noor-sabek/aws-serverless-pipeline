# Container image for the service requests API.
#
# This packages the same business logic the Lambda functions run
# (src/common) behind the small standard library HTTP server in
# app.py, so the system can also run as a plain container: on a
# laptop, in CI, or on Kubernetes with the manifests in the k8s
# folder at the repository root.
#
# In the default in memory mode the image needs no third party
# packages at all, which keeps it small and quick to build and scan.
# The DynamoDB mode (REQUESTS_TABLE set) needs boto3; install
# requirements.txt into the image if you want that mode in a
# container as well.
#
# Build from the repository root:
#   docker build -f containers/api/Dockerfile -t service-requests-api .
# Run it:
#   docker run -p 8080:8080 service-requests-api
# Then:
#   curl -X POST localhost:8080/requests -H 'Content-Type: application/json' -d '{"title": "Try it", "category": "it"}'
#   curl localhost:8080/requests

FROM python:3.12-slim

WORKDIR /app

# The business logic, shared unchanged with the Lambda functions.
COPY src/common /app/common
# The HTTP server and its in memory store.
COPY containers/api/app.py containers/api/store.py /app/

ENV PYTHONPATH=/app \
    HOST=0.0.0.0 \
    PORT=8080

# Run as an unprivileged user, never as root.
RUN useradd --system appuser
USER appuser

EXPOSE 8080

CMD ["python", "app.py"]
