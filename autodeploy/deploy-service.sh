#!/bin/bash
set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Plant Count Service - Full Deployment${NC}"
echo -e "${GREEN}========================================${NC}"

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

# Step 1: Check prerequisites
echo -e "\n${YELLOW}[1/7] Checking prerequisites...${NC}"
command -v docker >/dev/null 2>&1 || { echo -e "${RED}Error: docker is not installed${NC}"; exit 1; }
command -v minikube >/dev/null 2>&1 || { echo -e "${RED}Error: minikube is not installed${NC}"; exit 1; }
command -v kubectl >/dev/null 2>&1 || { echo -e "${RED}Error: kubectl is not installed${NC}"; exit 1; }
echo -e "${GREEN}✓ All prerequisites installed${NC}"

# Step 2: Start Minikube if not running
echo -e "\n${YELLOW}[2/7] Checking Minikube status...${NC}"
if ! minikube status | grep -q "Running"; then
    echo "Starting Minikube..."
    minikube start --driver=docker --cpus=4 --memory=8192
else
    echo -e "${GREEN}✓ Minikube already running${NC}"
fi

# Get Minikube IP for later use
MINIKUBE_IP=$(minikube ip)
echo -e "${GREEN}Minikube IP: $MINIKUBE_IP${NC}"

# Step 3: Build Docker images with version tagging
echo -e "\n${YELLOW}[3/7] Building Docker images...${NC}"

# Get version from git commit hash
if git rev-parse --git-dir > /dev/null 2>&1; then
    VERSION=$(git rev-parse --short HEAD)
    echo "Using version tag: $VERSION"
else
    VERSION=$(date +%Y%m%d-%H%M%S)
    echo "Git not available, using timestamp: $VERSION"
fi

echo "Building server image..."
docker build -t plant-count-server:$VERSION -f server/Dockerfile .
docker tag plant-count-server:$VERSION plant-count-server:latest
echo -e "${GREEN}✓ Docker server image built (version: $VERSION)${NC}"
#echo "Building client image..."
#docker build -t plant-count-client:$VERSION -f client/Dockerfile .
#docker tag plant-count-client:$VERSION plant-count-client:latest
#echo -e "${GREEN}✓ Docker client image built (version: $VERSION)${NC}"

# Step 4: Load images into Minikube
echo -e "\n${YELLOW}[4/7] Loading images into Minikube...${NC}"
minikube image load plant-count-server:$VERSION
echo -e "${GREEN}✓ Server image loaded into Minikube${NC}"
#minikube image load plant-count-client:$VERSION
#echo -e "${GREEN}✓ Client image loaded into Minikube${NC}"

# Step 5: Deploy to Kubernetes
echo -e "\n${YELLOW}[5/7] Deploying to Kubernetes...${NC}"
kubectl apply -f k8s/server-deployment-minikube.yaml

# Update deployment to use the new image version
echo "Updating deployment with version $VERSION..."
kubectl set image deployment/plant-count-server server=plant-count-server:$VERSION
echo -e "${GREEN}✓ Kubernetes resources applied and updated (version: $VERSION)${NC}"

# Step 6: Wait for pods to be ready
echo -e "\n${YELLOW}[6/7] Waiting for pods to be ready...${NC}"
kubectl wait --for=condition=ready pod -l app=plant-count-server --timeout=300s
echo -e "${GREEN}✓ Pods are ready${NC}"

# Step 7: Configure WSL port forwarding with socat
echo -e "\n${YELLOW}[7/7] Configuring WSL port forwarding...${NC}"

# Check if socat is installed
if ! command -v socat >/dev/null 2>&1; then
    echo "Installing socat..."
    sudo apt-get update && sudo apt-get install -y socat
fi

# Create systemd service for port forwarding
SYSTEMD_SERVICE="/etc/systemd/system/plant-count-forward.service"
if [ ! -f "$SYSTEMD_SERVICE" ]; then
    echo "Creating systemd service for port forwarding..."
    sudo tee $SYSTEMD_SERVICE > /dev/null <<EOF
[Unit]
Description=Plant Count Service Port Forwarding
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/socat TCP-LISTEN:7677,bind=0.0.0.0,fork,reuseaddr TCP:${MINIKUBE_IP}:30677
Restart=always
RestartSec=5
User=$USER

[Install]
WantedBy=multi-user.target
EOF
    
    sudo systemctl daemon-reload
    sudo systemctl enable plant-count-forward.service
    sudo systemctl start plant-count-forward.service
    echo -e "${GREEN}✓ Systemd service created and started${NC}"
else
    # Update the service with the new Minikube IP
    sudo sed -i "s/TCP:[0-9.]*:30677/TCP:${MINIKUBE_IP}:30677/" $SYSTEMD_SERVICE
    sudo systemctl daemon-reload
    sudo systemctl restart plant-count-forward.service
    echo -e "${GREEN}✓ Systemd service updated and restarted${NC}"
fi

# Get WSL IP for Windows nginx configuration
WSL_IP=$(hostname -I | awk '{print $1}')

echo -e "\n${GREEN}========================================${NC}"
echo -e "${GREEN}Deployment Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "Service is accessible at:"
echo -e "  - From WSL: ${GREEN}http://localhost:7677${NC}"
echo -e "  - From Windows: ${GREEN}http://${WSL_IP}:7677${NC}"
echo -e "  - Minikube Direct: ${GREEN}http://${MINIKUBE_IP}:30677${NC}"
echo ""
echo -e "Next steps:"
echo -e "  1. Configure Windows nginx to forward port 7677 to ${GREEN}${WSL_IP}:7677${NC}"
echo -e "  2. Use ${YELLOW}setup-windows-nginx.ps1${NC} script on Windows"
echo -e "  3. Configure router port forwarding: ${GREEN}external_ip:7677 → windows_ip:7677${NC}"
echo ""
echo -e "Check service status with: ${YELLOW}./auto_deploy/check-status.sh${NC}"
