#!/bin/sh

set -e

pipenv run python tests/pve_battles.py 1
pipenv run python tests/bet_pve_battles.py 1

echo "\nAll tests passed!"
