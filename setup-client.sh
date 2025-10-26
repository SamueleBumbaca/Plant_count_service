#!/bin/bash

# Client Setup Script
# Run this on the client machine (laptop)
# This script builds a Docker image for the GUI client

set -e

echo "=========================================="
echo "Plant Count Service - Client Setup"
echo "=========================================="
echo ""

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "Error: Docker is not installed"
    echo "Please install Docker first:"
    echo "  https://docs.docker.com/get-docker/"
    exit 1
fi

echo "✓ Docker is installed"
echo ""

# Load default SERVER_URL from IP_ports if available
DEFAULT_SERVER_URL="http://localhost:7677"
if [ -f "IP_ports" ]; then
  source <(grep -E '^(EXTERNAL_IP|SERVER_PORT)=' IP_ports)
  DEFAULT_SERVER_URL="http://${EXTERNAL_IP:-localhost}:${SERVER_PORT:-7677}"
fi

# Ask for server URL
read -p "Enter server URL (default: $DEFAULT_SERVER_URL): " SERVER_URL
SERVER_URL=${SERVER_URL:-$DEFAULT_SERVER_URL}

echo ""
echo "Step 1: Testing server connection..."
if curl -s --connect-timeout 5 "$SERVER_URL/" > /dev/null; then
    echo "✓ Server is reachable at $SERVER_URL"
else
    echo "⚠ Warning: Cannot reach server at $SERVER_URL"
    echo "  Make sure the server is running and accessible"
fi
echo ""

echo "Step 2: Creating data directories..."
cd client
mkdir -p data/maps data/datasets data/tiles
echo "✓ Directories created"
echo ""

echo "Step 3: Building Docker image for GUI client..."
docker build -t plant-count-client:latest .
if [ $? -eq 0 ]; then
    echo "✓ Docker image built successfully"
else
    echo "✗ Failed to build Docker image"
    exit 1
fi
echo ""

echo "Step 4: Creating launcher script..."
cat > run_client.sh << EOF
#!/bin/bash

# Allow X11 connections from Docker
xhost +local:docker

# Run the Docker container with GUI support
docker run -it --rm \\
  --name plant-count-client \\
  -e DISPLAY=\$DISPLAY \\
  -e SERVER_URL=$SERVER_URL \\
  -v /tmp/.X11-unix:/tmp/.X11-unix \\
  -v \$(pwd)/data:/app/data \\
  --network host \\
  plant-count-client:latest

# Revoke X11 access after container stops
xhost -local:docker
EOF
chmod +x run_client.sh
echo "✓ Launcher script created"
echo ""

cd ..

echo "=========================================="
echo "✓ Client Setup Complete!"
echo "=========================================="
echo ""
echo "The Docker image 'plant-count-client:latest' has been created."
echo ""
echo "To run the GUI client in Docker:"
echo "  cd client"
echo "  ./run_client.sh"
echo ""
echo "The client will connect to: $SERVER_URL"
echo ""
echo "Note: The client requires X11 display support."
echo "      Data will be persisted in ./client/data/"
echo ""
