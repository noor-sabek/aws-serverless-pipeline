# Container image for the report Lambda.
#
# The other three functions deploy as plain zip files because they
# only need the standard library and boto3, which the Lambda runtime
# already provides. The report function needs pandas, and packaging it
# as a container image is the cleanest way to ship a large dependency.
# See the Containers section of the README for the reasoning.
#
# Build and push (background reference only, this project is verified
# locally and is not deployed):
#   docker build -t service-requests-report .
#   docker tag service-requests-report <account>.dkr.ecr.<region>.amazonaws.com/service-requests-report:latest
#   docker push <account>.dkr.ecr.<region>.amazonaws.com/service-requests-report:latest

FROM public.ecr.aws/lambda/python:3.12

# Install the one heavy dependency into the task root.
COPY requirements-report.txt ${LAMBDA_TASK_ROOT}/
RUN pip install -r ${LAMBDA_TASK_ROOT}/requirements-report.txt --target "${LAMBDA_TASK_ROOT}"

# Copy the application code.
COPY src/handlers ${LAMBDA_TASK_ROOT}/handlers
COPY src/common ${LAMBDA_TASK_ROOT}/common

CMD ["handlers.report.handler"]
