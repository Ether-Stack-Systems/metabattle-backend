#!/bin/bash

source .env

DIR_NAME=$(basename "$PWD")
CONTAINER_NAME="${DIR_NAME}_mongodb_1"
MONGODB_PORT=${MONGODB_PORT:-27017}

DUMP_DIR="/home/metaflexer/"

docker exec -i $CONTAINER_NAME sh -c "mongodump --archive --port $MONGODB_PORT" > "$DUMP_DIR/db.dump.new"
