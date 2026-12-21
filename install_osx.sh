#!/usr/bin/env bash

python=${1:-python3}
pypi_index=${2:-https://pypi.vnpy.com}

"$python" -m pip install --upgrade pip wheel --index-url "$pypi_index" || exit 1

# Install VeighNa
"$python" -m pip install --only-binary=ta-lib ".[gui]" --index-url "$pypi_index"
