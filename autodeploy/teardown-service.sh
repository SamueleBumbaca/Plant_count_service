#!/bin/bash
set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${RED}========================================${NC}"
echo -e "${RED}Plant Count Service - Complete Teardown${NC}"
echo -e "${RED}========================================${NC}"

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

# Confirmation prompt
read -p "This will stop and remove all service components. Continue? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Teardown cancelled."
    exit 0
fi

# Step 1: Delete Kubernetes resources
echo -e "\n${YELLOW}[1/4] Deleting Kubernetes resources...${NC}"
kubectl delete -f k8s/server-deployment-minikube.yaml --ignore-not-found=true
echo -e "${GREEN}✓ Kubernetes resources deleted${NC}"

# Step 2: Stop and disable systemd service
echo -e "\n${YELLOW}[2/4] Stopping port forwarding service...${NC}"
if systemctl is-active --quiet plant-count-forward.service; then
    sudo systemctl stop plant-count-forward.service
    sudo systemctl disable plant-count-forward.service
    echo -e "${GREEN}✓ Systemd service stopped and disabled${NC}"
else
    echo "Service not running"
fi

# Step 3: Remove systemd service file
SYSTEMD_SERVICE="/etc/systemd/system/plant-count-forward.service"
if [ -f "$SYSTEMD_SERVICE" ]; then
    sudo rm $SYSTEMD_SERVICE
    sudo systemctl daemon-reload
    echo -e "${GREEN}✓ Systemd service file removed${NC}"
fi

# Step 4: Stop Minikube (optional)
echo -e "\n${YELLOW}[4/4] Minikube cleanup...${NC}"
read -p "Stop Minikube cluster? (y/N) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    minikube stop
    echo -e "${GREEN}✓ Minikube stopped${NC}"
    
    read -p "Delete Minikube cluster? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        minikube delete
        echo -e "${GREEN}✓ Minikube cluster deleted${NC}"
    fi
else
    echo "Minikube left running"
fi

echo -e "\n${GREEN}========================================${NC}"
echo -e "${GREEN}Teardown Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "The following were removed:"
echo -e "  - Kubernetes deployments and services"
echo -e "  - Port forwarding systemd service"
echo -e "  - WSL port forwarding (socat)"
echo ""
echo -e "${YELLOW}Note: Docker images and Windows nginx config were NOT removed.${NC}"
echo -e "To remove Docker images manually:"
echo -e "  ${YELLOW}docker rmi plant-count-server:latest plant-count-client:latest${NC}"
