#!/bin/sh

set -e

pipenv run python -m tests.pve_battles "$@"
pipenv run python -m tests.bet_pve_battles "$@"

echo "\nOK LFG BRO WAGMI!"
