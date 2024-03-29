#!/bin/sh

set -e

pipenv run python -m tests.run_all "$@"

echo "\nOK LFG BRO WAGMI!"
