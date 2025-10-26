#!/bin/bash

# Legacy Script Wrapper
# This script provides access to old deployment scripts
# New deployments should use ./auto_deploy/deploy-service.sh

echo "=========================================="
echo "NOTICE: Legacy Scripts"
echo "=========================================="
echo ""
echo "Legacy scripts have been moved to: ./auto_deploy/old/"
echo ""
echo "Available legacy scripts:"
echo "  - deploy.sh           (old Kubernetes deployment)"
echo "  - start-local.sh      (Docker Compose local dev)"
echo "  - monitor.sh          (basic monitoring)"
echo "  - setup-client.sh     (client setup)"
echo "  - setup-k8s-access.sh (K8s access configuration)"
echo ""
echo "NEW automated deployment scripts (recommended):"
echo "  - ./auto_deploy/deploy-service.sh     (full deployment)"
echo "  - ./auto_deploy/restart-service.sh    (quick restart)"
echo "  - ./auto_deploy/check-status.sh       (comprehensive status)"
echo "  - ./auto_deploy/teardown-service.sh   (complete cleanup)"
echo ""
echo "For more information, see:"
echo "  ./auto_deploy/README.md"
echo "  ./auto_deploy/LEGACY.md"
echo ""

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Ask which legacy script to run
echo "Which legacy script do you want to run?"
echo "  1) deploy.sh"
echo "  2) start-local.sh"
echo "  3) monitor.sh"
echo "  4) setup-client.sh"
echo "  5) setup-k8s-access.sh"
echo "  0) Cancel"
echo ""
read -p "Enter choice [0-5]: " choice

case $choice in
    1)
        echo "Running legacy deploy.sh..."
        bash "$SCRIPT_DIR/old/deploy.sh"
        ;;
    2)
        echo "Running legacy start-local.sh..."
        bash "$SCRIPT_DIR/old/start-local.sh"
        ;;
    3)
        echo "Running legacy monitor.sh..."
        bash "$SCRIPT_DIR/old/monitor.sh"
        ;;
    4)
        echo "Running legacy setup-client.sh..."
        bash "$SCRIPT_DIR/old/setup-client.sh"
        ;;
    5)
        echo "Running legacy setup-k8s-access.sh..."
        bash "$SCRIPT_DIR/old/setup-k8s-access.sh"
        ;;
    0)
        echo "Cancelled."
        exit 0
        ;;
    *)
        echo "Invalid choice. Exiting."
        exit 1
        ;;
esac
