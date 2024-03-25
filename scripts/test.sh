#!/bin/sh

set -e

pipenv run python tests/pve_battles.py
pipenv run python tests/bet_pve_battles.py

echo "\nAll tests passed!"
