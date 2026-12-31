#!/usr/bin/env bash
# One command local run: sets up the environment, installs the
# dependencies, runs the full test suite against mocked AWS services,
# then runs the end to end simulation. No AWS account is involved.
#
# Usage: ./run_demo.sh
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "Creating virtual environment in .venv ..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

echo "Installing dependencies ..."
pip install --quiet -r requirements-dev.txt

echo "Running the test suite ..."
python -m pytest tests/ -q

echo "Running the end to end simulation ..."
python demo/simulate.py

echo
echo "Done. The simulation transcript is in demo/simulation_output.txt"
echo "and the report it produced is in demo/sample_report.csv."
