#!/bin/sh

set -e

pipenv run python tests/pve_battles.py 1 --no-auth
pipenv run python tests/bet_pve_battles.py 1 --no-auth

echo "\nAll tests passed!"
