#!/bin/bash
set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Plant Count Service - Quick Restart${NC}"
echo -e "${GREEN}========================================${NC}"

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

# Step 1: Rebuild Docker images with version tagging
echo -e "\n${YELLOW}[1/4] Rebuilding Docker images...${NC}"

# Get version from git commit hash
if git rev-parse --git-dir > /dev/null 2>&1; then
    VERSION=$(git rev-parse --short HEAD)
    echo "Using version tag: $VERSION"
else
    VERSION=$(date +%Y%m%d-%H%M%S)
    echo "Git not available, using timestamp: $VERSION"
fi

docker build -t plant-count-server:$VERSION -f server/Dockerfile .
docker tag plant-count-server:$VERSION plant-count-server:latest
echo -e "${GREEN}✓ Server image rebuilt (version: $VERSION)${NC}"

# Step 2: Load images into Minikube
echo -e "\n${YELLOW}[2/4] Loading images into Minikube...${NC}"
minikube image load plant-count-server:$VERSION
echo -e "${GREEN}✓ Images loaded${NC}"

# Step 3: Update Kubernetes deployment with new version
echo -e "\n${YELLOW}[3/4] Updating Kubernetes deployment...${NC}"
kubectl set image deployment/plant-count-server server=plant-count-server:$VERSION
echo -e "${GREEN}✓ Deployment updated with version $VERSION${NC}"

# Step 4: Wait for rollout to complete
echo -e "\n${YELLOW}[4/4] Waiting for rollout to complete...${NC}"
kubectl rollout status deployment/plant-count-server --timeout=300s
echo -e "${GREEN}✓ Rollout complete${NC}"

echo -e "\n${GREEN}========================================${NC}"
echo -e "${GREEN}Service Restarted Successfully!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "Check pods status: ${YELLOW}kubectl get pods${NC}"
echo -e "Check service logs: ${YELLOW}kubectl logs -f deployment/plant-count-server${NC}"
