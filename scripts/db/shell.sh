#!/bin/bash

source .env

DIR_NAME=$(basename "$PWD")
CONTAINER_NAME="${DIR_NAME}_mongodb_1"

docker exec -i "$CONTAINER_NAME" sh -c "mongosh --port ${MONGODB_PORT}"
