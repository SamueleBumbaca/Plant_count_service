# Plant Count Service - Automated Deployment

This directory contains automated deployment scripts for the Plant Count Service. These scripts handle the complete deployment workflow from building Docker images to configuring network access.

## Network Configuration

**IMPORTANT:** All IP addresses and ports are configured in the `IP_ports` file in the project root. See `NETWORK_CONFIG.md` for details on setting up your environment-specific configuration.

Copy `IP_ports.example` to `IP_ports` and update with your actual values before deployment.

## Network Architecture

The service uses a multi-layer network stack for external access:

```
External IP:SERVER_PORT (from IP_ports: EXTERNAL_IP)
    ↓
Windows nginx:SERVER_PORT (from IP_ports: WINDOWS_NGINX_IP)
    ↓
WSL socat:SERVER_PORT (from IP_ports: WSL_IP)
    ↓
Minikube:MINIKUBE_NODE_PORT (from IP_ports: MINIKUBE_IP)
    ↓
Kubernetes Service
    ↓
Pods (2 replicas)
```

## Scripts Overview

### 1. `deploy-service.sh` - Full Deployment
Complete deployment from scratch. This is the main deployment script.

**What it does:**
- Checks prerequisites (docker, minikube, kubectl)
- Starts Minikube if not running
- Builds Docker images
- Loads images into Minikube
- Deploys to Kubernetes
- Configures WSL port forwarding with socat
- Creates systemd service for persistent forwarding

**Usage:**
```bash
./autodeploy/deploy-service.sh
```

**Prerequisites:**
- Docker installed and running
- Minikube installed
- kubectl installed
- Sudo access (for systemd service)

**First-time deployment:** Run this script first, then configure Windows nginx using `setup-windows-nginx.ps1`.

---

### 2. `restart-service.sh` - Quick Restart
Fast restart after code changes. Use this for quick iterations during development.

**What it does:**
- Rebuilds Docker images
- Loads updated images into Minikube
- Restarts Kubernetes deployment
- Waits for rollout to complete

**Usage:**
```bash
./autodeploy/restart-service.sh
```

**When to use:**
- After modifying server code
- After changing Dockerfile
- Quick testing of code changes

**Note:** This does NOT rebuild client code. For client changes, use full deployment.

---

### 3. `teardown-service.sh` - Complete Teardown
Removes all service components. Interactive with confirmation prompts.

**What it does:**
- Deletes Kubernetes resources
- Stops and disables systemd service
- Removes systemd service file
- Optionally stops/deletes Minikube cluster

**Usage:**
```bash
./autodeploy/teardown-service.sh
```

**Interactive prompts:**
- Confirm teardown
- Stop Minikube? (optional)
- Delete Minikube cluster? (optional)

**What it does NOT remove:**
- Docker images (remove manually with `docker rmi`)
- Windows nginx configuration
- Downloaded model files

---

### 4. `check-status.sh` - Status Check
Comprehensive status check for all service components.

**What it checks:**
- Docker status and images
- Minikube status and IP
- Kubernetes pods, services, deployments
- Port forwarding systemd service
- Network connectivity (localhost, WSL IP, Minikube IP)

**Usage:**
```bash
./autodeploy/check-status.sh
```

**Output includes:**
- ✓/✗ status indicators
- Component versions and IPs
- Connectivity test results
- Quick command references

---

### 5. `setup-windows-nginx.ps1` - Windows Nginx Configuration
PowerShell script to configure nginx on Windows for port forwarding.

**What it does:**
- Auto-detects WSL IP address
- Checks nginx installation
- Backs up existing configuration
- Creates nginx.conf with proper settings
- Starts nginx service

**Usage (run in PowerShell as Administrator):**
```powershell
# Auto-detect WSL IP
.\autodeploy\setup-windows-nginx.ps1

# Or specify WSL IP manually (use value from IP_ports file)
.\autodeploy\setup-windows-nginx.ps1 -WslIp "<WSL_IP from IP_ports>"

# Custom nginx path
.\autodeploy\setup-windows-nginx.ps1 -NginxPath "C:\custom\nginx" -WslIp "<WSL_IP from IP_ports>"
```

**Prerequisites:**
- nginx downloaded and extracted to C:\nginx (or custom path)
- PowerShell with Administrator privileges
- WSL running
- `IP_ports` file configured (see `NETWORK_CONFIG.md`)

**Configuration details:**
- Listen port: Configured in IP_ports (SERVER_PORT)
- Proxy target: WSL_IP:SERVER_PORT from IP_ports
- Max body size: 100M (for training data)
- Timeouts: 300s (for long-running training)

---

## Complete Deployment Workflow

### First-Time Setup

0. **Configure Network Settings:**
   ```bash
   # Copy the example configuration
   cp IP_ports.example IP_ports
   
   # Edit IP_ports with your actual network values
   nano IP_ports  # or use your preferred editor
   ```
   
   See `NETWORK_CONFIG.md` for detailed configuration instructions.

1. **On WSL (Linux):**
   ```bash
   cd /path/to/Plant_count_service_0.1
   ./autodeploy/deploy-service.sh
   ```
   
   This deploys the service and shows the WSL IP address.

2. **On Windows (PowerShell as Administrator):**
   ```powershell
   cd \path\to\Plant_count_service_0.1
   .\autodeploy\setup-windows-nginx.ps1
   ```
   
   This configures nginx to forward to WSL.

3. **On your router:**
   Configure port forwarding using values from your `IP_ports` file:
   - External IP: Your EXTERNAL_IP from IP_ports
   - External Port: SERVER_PORT from IP_ports
   - Internal IP: WINDOWS_NGINX_IP from IP_ports
   - Internal Port: SERVER_PORT from IP_ports

4. **Verify deployment:**
   ```bash
   ./autodeploy/check-status.sh
   ```

### Testing Access

Use the values from your `IP_ports` file:

```bash
# From WSL
curl http://localhost:${SERVER_PORT}

# From Windows (use WINDOWS_NGINX_IP)
curl http://${WINDOWS_NGINX_IP}:${SERVER_PORT}

# From external network (use EXTERNAL_IP)
curl http://${EXTERNAL_IP}:${SERVER_PORT}
```

### After Code Changes

```bash
# Quick restart (server code only)
./autodeploy/restart-service.sh

# Full redeployment (if needed)
./autodeploy/deploy-service.sh
```

---

## Troubleshooting

### Service not accessible from Windows

1. Check WSL port forwarding:
   ```bash
   sudo systemctl status plant-count-forward.service
   # Check for SERVER_PORT from IP_ports (typically 7677)
   ss -tlnp | grep <SERVER_PORT>
   ```

2. Check WSL IP hasn't changed:
   ```bash
   hostname -I
   ```

3. Restart port forwarding if IP changed:
   ```bash
   ./autodeploy/deploy-service.sh
   ```

### Service not accessible externally

1. Verify Windows nginx is running:
   ```powershell
   Get-Process nginx
   ```

2. Check nginx configuration:
   ```powershell
   cd C:\nginx
   .\nginx.exe -t
   ```

3. Verify router port forwarding:
   - Check router admin panel
   - Ensure external SERVER_PORT → WINDOWS_NGINX_IP:SERVER_PORT (values from IP_ports)

### Pods not starting

1. Check pod status:
   ```bash
   kubectl get pods -l app=plant-count-server
   kubectl describe pod <pod-name>
   ```

2. Check logs:
   ```bash
   kubectl logs deployment/plant-count-server
   ```

3. Verify images loaded:
   ```bash
   minikube image ls | grep plant-count
   ```

### Minikube IP changed

If Minikube is restarted, its IP may change. Update port forwarding:

```bash
./autodeploy/deploy-service.sh
```

This will update the socat service with the new Minikube IP.

---

## Common Commands

### View logs
```bash
kubectl logs -f deployment/plant-count-server
```

### Scale deployment
```bash
kubectl scale deployment/plant-count-server --replicas=3
```

### Access Kubernetes dashboard
```bash
minikube dashboard
```

### Restart nginx on Windows
```powershell
cd C:\nginx
.\nginx.exe -s stop
Start-Sleep -Seconds 2
.\nginx.exe
```

### Check port forwarding
```bash
sudo systemctl status plant-count-forward.service
sudo journalctl -u plant-count-forward.service -f
```

---

## Configuration Files

### Systemd Service
Location: `/etc/systemd/system/plant-count-forward.service`

Auto-created by `deploy-service.sh`. Provides persistent port forwarding even after WSL restarts.

### Nginx Configuration
Location: `C:\nginx\conf\nginx.conf`

Auto-created by `setup-windows-nginx.ps1`. Backs up existing config before modifications.

### Kubernetes Manifests
Location: `../k8s/server-deployment-minikube.yaml`

Contains deployment, service, and configuration for Kubernetes resources.

---

## Requirements

### On WSL/Linux:
- Docker
- Minikube
- kubectl
- socat (auto-installed by deploy script)
- systemd (for persistent port forwarding)

### On Windows:
- nginx (download from http://nginx.org/en/download.html)
- PowerShell with Administrator privileges
- WSL2 installed and running

### Network Requirements:
- Router access for port forwarding configuration
- Static or stable Windows IP address (DHCP reservation recommended)
- Firewall rules allowing SERVER_PORT (configured in IP_ports)
- `IP_ports` file configured with your environment-specific values

---

## Security Considerations

1. **Nginx body size limit:** Currently set to 100M for training data. Adjust in nginx.conf if needed.

2. **External access:** Service is exposed to the internet. Consider adding authentication.

3. **Firewall rules:** Ensure only necessary ports are exposed.

4. **Model files:** Large model files (>100MB) are NOT in git. Download separately with provided scripts.

---

## Support

For issues or questions:
1. Check status: `./autodeploy/check-status.sh`
2. View logs: `kubectl logs -f deployment/plant-count-server`
3. Review troubleshooting section above
4. Check main project documentation: `../README.md`
