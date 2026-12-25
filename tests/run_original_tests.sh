#!/bin/sh
# Runs html2text's own tests on this package: run_original_tests.sh FOLDER, the unpacked source of html2text
# 2025.4.15. PYTHON names a Python that has pytest.
here="$(cd "$(dirname "$0")" && pwd)"
PYTHONPATH="$here/as_html2text:$here/.." exec "${PYTHON:-python3}" -m pytest -q -p no:cacheprovider "${1:?folder}/test"
