#!/usr/bin/env bash

python=${1:-python3}
pypi_index=${2:-https://pypi.vnpy.com}

"$python" -m pip install --upgrade pip wheel --index-url "$pypi_index" || exit 1

# Install local Chinese language environment
if [[ $EUID -eq 0 ]]; then
    locale-gen zh_CN.GB18030
fi

# Install VeighNa
"$python" -m pip install --only-binary=ta-lib ".[gui]" --index-url "$pypi_index"
