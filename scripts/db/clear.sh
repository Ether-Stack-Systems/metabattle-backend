#!/bin/bash

source .env

CONTAINER_NAME="${SERVICE_NAME}_mongodb_1"

docker exec -i "$CONTAINER_NAME" sh -c "mongosh ${SERVICE_NAME} --port ${MONGODB_PORT} --eval 'db.dropDatabase()'"
