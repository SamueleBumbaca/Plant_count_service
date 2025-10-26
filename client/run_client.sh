#!/bin/bash

# Allow X11 connections from Docker
xhost +local:docker

# Load SERVER_URL from IP_ports if available
if [ -f "../IP_ports" ]; then
  source <(grep -E '^(EXTERNAL_IP|SERVER_PORT)=' ../IP_ports)
  SERVER_URL="http://${EXTERNAL_IP}:${SERVER_PORT}"
elif [ -f "IP_ports" ]; then
  source <(grep -E '^(EXTERNAL_IP|SERVER_PORT)=' IP_ports)
  SERVER_URL="http://${EXTERNAL_IP}:${SERVER_PORT}"
else
  # Fallback to environment variable or default
  SERVER_URL="${SERVER_URL:-http://localhost:7677}"
fi

echo "Starting Plant Count Client..."
echo "Server URL: $SERVER_URL"
echo "Log files will be saved to: /tmp/plant_count_client_*.log"
echo ""

# Run the Docker container with GUI support
docker run -it --rm \
  --name plant-count-client \
  -e DISPLAY=$DISPLAY \
  -e SERVER_URL="$SERVER_URL" \
  -v /tmp/.X11-unix:/tmp/.X11-unix \
  -v /tmp:/tmp \
  -v $(pwd)/data:/app/data \
  --network host \
  plant-count-client:latest

# Revoke X11 access after container stops
xhost -local:docker

echo ""
echo "Client closed. Check logs in /tmp/plant_count_client_*.log"

