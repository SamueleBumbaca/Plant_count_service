#!/bin/bash

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}Plant Count Service - Status Check${NC}"
echo -e "${BLUE}========================================${NC}"

# Function to check if a command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to print status
print_status() {
    if [ $1 -eq 0 ]; then
        echo -e "${GREEN}✓${NC} $2"
    else
        echo -e "${RED}✗${NC} $2"
    fi
}

# Check Docker
echo -e "\n${YELLOW}Docker Status:${NC}"
if command_exists docker; then
    if docker info >/dev/null 2>&1; then
        print_status 0 "Docker is running"
        echo "  Images:"
        docker images | grep -E "plant-count|REPOSITORY" || echo "  No plant-count images found"
    else
        print_status 1 "Docker daemon not running"
    fi
else
    print_status 1 "Docker not installed"
fi

# Check Minikube
echo -e "\n${YELLOW}Minikube Status:${NC}"
if command_exists minikube; then
    if minikube status | grep -q "Running"; then
        print_status 0 "Minikube is running"
        MINIKUBE_IP=$(minikube ip)
        echo "  IP: $MINIKUBE_IP"
    else
        print_status 1 "Minikube not running"
    fi
else
    print_status 1 "Minikube not installed"
fi

# Check Kubernetes
echo -e "\n${YELLOW}Kubernetes Status:${NC}"
if command_exists kubectl; then
    if kubectl cluster-info >/dev/null 2>&1; then
        print_status 0 "kubectl can connect to cluster"
        
        echo -e "\n  ${YELLOW}Pods:${NC}"
        kubectl get pods -l app=plant-count-server 2>/dev/null || echo "  No pods found"
        
        echo -e "\n  ${YELLOW}Services:${NC}"
        kubectl get services -l app=plant-count-server 2>/dev/null || echo "  No services found"
        
        echo -e "\n  ${YELLOW}Deployments:${NC}"
        kubectl get deployments -l app=plant-count-server 2>/dev/null || echo "  No deployments found"
    else
        print_status 1 "Cannot connect to Kubernetes cluster"
    fi
else
    print_status 1 "kubectl not installed"
fi

# Check Port Forwarding Service
echo -e "\n${YELLOW}Port Forwarding Status:${NC}"
SYSTEMD_SERVICE="plant-count-forward.service"
if systemctl list-units --full -all | grep -q "$SYSTEMD_SERVICE"; then
    if systemctl is-active --quiet $SYSTEMD_SERVICE; then
        print_status 0 "Systemd service is running"
        echo "  Service: $SYSTEMD_SERVICE"
    else
        print_status 1 "Systemd service exists but not running"
    fi
else
    print_status 1 "Systemd service not configured"
fi

# Check if socat is listening
if command_exists socat; then
    if ss -tlnp | grep -q ":7677"; then
        print_status 0 "Port 7677 is listening (WSL)"
        WSL_IP=$(hostname -I | awk '{print $1}')
        echo "  WSL IP: $WSL_IP"
    else
        print_status 1 "Port 7677 not listening"
    fi
fi

# Test service connectivity
echo -e "\n${YELLOW}Service Connectivity:${NC}"

# Test localhost
if curl -s -f http://localhost:7677 >/dev/null 2>&1; then
    print_status 0 "Service accessible from localhost:7677"
else
    print_status 1 "Service not accessible from localhost:7677"
fi

# Test WSL IP
WSL_IP=$(hostname -I | awk '{print $1}')
if [ -n "$WSL_IP" ]; then
    if curl -s -f http://$WSL_IP:7677 >/dev/null 2>&1; then
        print_status 0 "Service accessible from WSL IP ($WSL_IP:7677)"
    else
        print_status 1 "Service not accessible from WSL IP ($WSL_IP:7677)"
    fi
fi

# Test Minikube IP
if command_exists minikube && minikube status | grep -q "Running"; then
    MINIKUBE_IP=$(minikube ip)
    if curl -s -f http://$MINIKUBE_IP:30677 >/dev/null 2>&1; then
        print_status 0 "Service accessible from Minikube IP ($MINIKUBE_IP:30677)"
    else
        print_status 1 "Service not accessible from Minikube IP ($MINIKUBE_IP:30677)"
    fi
fi

# Network Information
echo -e "\n${YELLOW}Network Information:${NC}"
echo "  WSL IP: $(hostname -I | awk '{print $1}')"
if command_exists minikube && minikube status | grep -q "Running"; then
    echo "  Minikube IP: $(minikube ip)"
    echo "  NodePort: 30677"
fi
echo "  WSL Forward Port: 7677"

echo -e "\n${BLUE}========================================${NC}"
echo -e "${BLUE}Status Check Complete${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""
echo -e "Quick commands:"
echo -e "  View logs: ${YELLOW}kubectl logs -f deployment/plant-count-server${NC}"
echo -e "  Restart service: ${YELLOW}./auto_deploy/restart-service.sh${NC}"
echo -e "  Test endpoint: ${YELLOW}curl http://localhost:7677${NC}"
