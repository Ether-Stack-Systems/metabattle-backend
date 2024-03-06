#!/usr/bin/env bash

source .env

mongo "localhost:${MONGODB_PORT}/${SERVICE_NAME}" --eval "db.dropDatabase()"
