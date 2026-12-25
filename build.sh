#!/bin/sh
# Builds the shared library next to the Python package. BLOOD names the compiler.
cd "$(dirname "$0")/blood" && "${BLOOD:-blood}" build h2t --emit cdylib -o ../html2text_blood/_core.dylib "$@"
