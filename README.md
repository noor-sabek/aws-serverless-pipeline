# aws-serverless-cicd

A small system with a production shaped delivery pipeline, in two shapes: serverless on AWS, and containers on Kubernetes, built and verified entirely on a local machine.

## The story

In 2022 I finished a course called AWS Cloud Tools and Techniques at Tsofen. The final project was a single Lambda function that built a tiny pandas table and printed it, plus a CodeBuild pipeline that zipped the code and pushed it to AWS. It worked, and it taught me the shape of cloud deployment. It also committed thousands of vendored library files to git, had no tests, no infrastructure as code, and permissions that were never really thought about.

This project is that exercise grown up. It takes the same ingredients, Lambda, pandas, a zip based deploy driven by the AWS CLI, and builds a complete little system around them: an API, real storage, least privilege permissions, infrastructure as code, two CI systems side by side, and a test suite that proves the code works before anything is packaged. The pandas table is still here. It just has a job now.

## What the system does

The system is a service requests API, the kind an internal IT or operations team would use to track small jobs.

- A client creates a service request with a title, a description, and a category.
- Requests are listed, optionally filtered by status, and fetched one at a time.
- Once a day, a scheduled function reads all requests, builds a summary table with pandas, and stores it as a CSV report in S3.

## Architecture

```mermaid
flowchart LR
    Client -->|POST /requests| API[API Gateway]
    Client -->|GET /requests| API
    Client -->|GET /requests/id| API
    API --> Create[Lambda: create request]
    API --> List[Lambda: list requests]
    API --> Get[Lambda: get request]
    Create -->|PutItem only| DDB[(DynamoDB)]
    List -->|Scan only| DDB
    Get -->|GetItem only| DDB
    Schedule[EventBridge, daily] --> Report[Lambda: report]
    Report -->|Scan| DDB
    Report -->|PutObject| S3[(S3 reports bucket)]
    Create --> Logs[CloudWatch Logs]
    List --> Logs
    Get --> Logs
    Report --> Logs
```

Handlers are thin on purpose. Each one only translates between API Gateway events and the business logic in `src/common/service.py`, so the rules of the system can be tested without any HTTP plumbing. All AWS access goes through boto3, and every resource name arrives through an environment variable, which is what makes the local verification below possible.

### One system, two shapes

The same system also runs as a containerized service, and the split between the two shapes is deliberate. The business logic lives in exactly one place, `src/common/service.py`, and each shape is only plumbing around it: Lambda handlers translate API Gateway events, the HTTP server in `containers/api/` translates real HTTP requests, and both answer with the same status codes and the same JSON shapes. Even the storage is pluggable behind the small table interface the service was written against, so the container shape can run on an in memory store with no AWS account at all, or on the same DynamoDB table the Lambdas use.

The serverless shape fits event shaped work: requests that arrive one at a time, a report that runs once a day, long quiet periods where running nothing should cost nothing. The container shape fits a service that is simply always on: steady traffic, a team that already operates a cluster, or a workload that needs to run somewhere AWS is not available. Neither shape is the grown up version of the other. They are two honest answers to two different operating questions, and keeping the business logic shared is what makes it cheap to offer both.

## How the course syllabus shows up in this project

The 2022 syllabus moved through a set of topics in order. Each one has a concrete home here.

| Syllabus topic | Where it lives in this project |
| --- | --- |
| Linux | The pipeline steps are plain shell: copying source trees, installing into a package folder, zipping artifacts |
| Security | One IAM role per function with a single DynamoDB action each, an S3 bucket with all public access blocked, no credentials anywhere in the code |
| Networking | API Gateway as the single public entry point, Lambda functions reachable only through it or through EventBridge |
| Version control (Git) | A clean repository where generated files cannot be committed by accident, see the note on `.gitignore` below |
| Python | All application code, handlers kept separate from business logic |
| AWS core services | Lambda, DynamoDB, S3, API Gateway, EventBridge, CloudWatch, IAM |
| AWS API (boto3) | Every storage call goes through boto3 in `src/common/storage.py` |
| Infrastructure as Code | The `terraform/` folder describes the entire system |
| Containers | Two images: the report function as a Lambda container image, and the API as a plain container image under `containers/api/`, see below |
| Kubernetes | A full manifest set under `k8s/` runs the API on a cluster: Deployment, Service, Ingress, autoscaler, and configuration, see below |
| CI/CD | A GitHub Actions workflow and a CodeBuild `buildspec.yml` that mirror each other step for step |
| AWS Associate topics | Least privilege IAM, log retention, pay per request DynamoDB, scheduled events, managed policies |

## The .gitignore fix

The original course project installed its dependencies into a `lib` folder and committed that folder, which pulled thousands of library files into the repository. The `.gitignore` in this project names that mistake directly and blocks it: `lib/`, packaging folders, zip artifacts, virtual environments, and Terraform state can never be committed. Dependencies are installed fresh by the pipeline, every time.

## Containers and Kubernetes

Containers appear twice, for two different reasons. The report function needs pandas, which is too large to treat casually in a zip file, so the root `Dockerfile` packages that one function as a Lambda container image based on the official AWS Lambda Python image. The API, meanwhile, is packaged by `containers/api/Dockerfile` as a plain container image: the shared business logic behind a small standard library HTTP server, with no third party packages needed in its default in memory mode. That second image is the one Kubernetes runs.

The `k8s/` folder holds a complete, commented manifest set for the API:

- A **Deployment** running 2 replicas, with CPU and memory requests and limits, and readiness and liveness probes against the `/readyz` and `/healthz` endpoints the server exposes for exactly this purpose.
- A **Service** giving the pods one stable in cluster address.
- An **Ingress** as the external HTTP entry point.
- A **HorizontalPodAutoscaler** scaling between 2 and 6 replicas on CPU.
- A **ConfigMap** carrying the server configuration, consumed as environment variables, so the same image runs unchanged everywhere.

One honest trade is written into this shape and worth stating plainly: in its default mode each pod keeps its own in memory copy of the requests, so the cluster shape demonstrates scaling, probes, and rolling availability rather than shared state. Point the pods at DynamoDB through the same environment variable the Lambdas use, and the state is shared again. The course this project grew out of ended with a Kubernetes cluster, so the cluster is not an afterthought here. It is one of the two shapes the system was always meant to have.

## Running it locally

There is no AWS account involved in developing or verifying this project, by design. DynamoDB and S3 are provided in memory by moto, a library that mocks AWS services, and the handlers run against those mocks exactly as they would run against the real services, because all access goes through boto3 and environment variables.

**Option 1: one command.** The run script sets up the environment, installs the dependencies, runs the full test suite, and then runs the end to end simulation:

```bash
./run_demo.sh
```

**Option 2: step by step.** The same steps, run manually:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# Run the test suite
python -m pytest tests/ -q

# Run the end to end simulation: creates requests through the real
# handlers, lists them, fetches one, then runs the report function
# and prints the CSV it wrote
python demo/simulate.py
```

The simulation transcript is saved in `demo/simulation_output.txt`, and the report it produced is saved in `demo/sample_report.csv`.

The container shape runs locally too, with no container runtime required, because the server is plain Python:

```bash
# Start the API server (in memory storage, port 8080)
PYTHONPATH=src:containers/api python containers/api/app.py

# In another terminal, talk to it like any HTTP client would
curl -X POST localhost:8080/requests -H 'Content-Type: application/json' -d '{"title": "Try it", "category": "it"}'
curl localhost:8080/requests
curl localhost:8080/requests/<id from the create response>
```

A transcript of a real local run, creates, a list, a fetch, a health check, and a 404, is saved in `containers/api/local_run_output.txt`. To run it as an actual container instead, build from the repository root with `docker build -f containers/api/Dockerfile -t service-requests-api .` and apply the manifests with `kubectl apply -f k8s/` on any cluster.

## Test results

Verified locally on Python 3.12 with moto 5.2.7, boto3 1.45.11, pandas 3.1.2, and pytest 9.2.0.

- 23 tests, 23 passed, 0 failed.
- The suite covers the business rules (validation, status filtering, sorting), the API handlers (success responses, bad JSON, missing fields, unknown ids), and the report function (summary counts written to S3, and the empty table case).
- The container shape has its own tests inside the same suite: the HTTP server is started on an ephemeral port and exercised with real HTTP calls, covering create, list with status filtering, fetch, bad JSON, missing fields, unknown ids, and the health endpoints the Kubernetes probes use. A separate test proves the in memory store speaks the same language as the DynamoDB table by running the business logic against it directly.
- The simulation created 4 requests through the create handler, listed them, fetched one, and the report function summarized them into a CSV with the correct counts per category.
- The container server was also run standalone and driven with curl: two creates, a list, a fetch, a health check, and a 404 for an unknown id, all answered correctly.
- Every Kubernetes manifest was parsed and cross checked: replica counts, resource requests and limits, probe paths, the autoscaler target, and the Service selector all agree with each other and with the server code.
- One real bug was found and fixed during development: timestamps were recorded at second precision, which made requests created within the same second sort unpredictably. Timestamps now use microsecond precision.

## How deployment would work on a real account

This section is background on how the pipeline is designed to deploy. It is not a plan: this project intentionally stays local, and no AWS account will be opened for it. The steps are documented so the design can be read and judged as a complete pipeline.

1. Provision the infrastructure once with Terraform: `terraform -chdir=terraform init`, then `terraform -chdir=terraform apply`. This creates the DynamoDB table, the S3 bucket, the four IAM roles, the Lambda functions, the API Gateway, the daily schedule, and the log groups.
2. On every push, the GitHub Actions workflow runs the tests and the simulation. Nothing is packaged unless they pass.
3. On the main branch, the workflow packages each function the way the 2022 project did: source copied into a clean package folder, dependencies installed into that folder when needed (only the report function needs pandas), the folder zipped.
4. The workflow then calls `aws lambda update-function-code` for each function with the matching zip file.
5. The CodeBuild `buildspec.yml` performs the identical steps inside AWS, for teams that prefer their builds to run there. Both files exist so the two approaches can be compared line by line.

Credentials for a real deployment would come from GitHub secrets or a CodeBuild role, never from anything stored in this repository.

## A note on verification

This project grows out of a real course project that did run on AWS: the 2022 final project for the Tsofen "AWS Cloud Tools and Techniques" course, built and deployed on a live AWS account at the time. The code in this repository is a rebuilt and expanded version of that project. The rebuilt code itself has been verified locally: DynamoDB and S3 are mocked in memory with moto, the handlers run against those mocks through the same boto3 code paths they would use against the real services, and the full test suite passes. The Terraform configuration and the deploy steps are written to production standard, and they describe the deployment the original project ran with, but the rebuilt code has not been redeployed as-is.

The Kubernetes side is similar. The container application is fully verified locally: unit tested, integration tested over real HTTP, and run standalone. The manifests are parsed, cross checked, and consistent with the code. They have not been applied to a live cluster in this rebuilt version, and no claim here says otherwise.

## Project layout

```
src/
  common/       storage access (boto3), business logic, responses, reporting
  handlers/     one thin Lambda handler per function
containers/
  api/          the API as a plain HTTP server, its in memory store, and its Dockerfile
k8s/            Kubernetes manifests for the container shape
tests/          pytest suite running against moto mocks and the real HTTP server
terraform/      the whole serverless system as code
demo/           local simulation script, its transcript, and a sample report
.github/workflows/deploy.yml   GitHub Actions pipeline
buildspec.yml                  CodeBuild pipeline mirroring it
Dockerfile                     container image for the report function
```
