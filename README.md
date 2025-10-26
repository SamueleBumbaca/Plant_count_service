# Plant Count Service v0.1

A distributed plant counting service using object detection with FastAPI backend and Tkinter GUI frontend.

## Quick Start

For automated deployment, see the [auto_deploy](./auto_deploy/README.md) directory with ready-to-use scripts:

```bash
# Full deployment (WSL/Linux)
./auto_deploy/deploy-service.sh

# Configure Windows nginx (PowerShell as Admin)
.\auto_deploy\setup-windows-nginx.ps1

# Check status
./auto_deploy/check-status.sh
```

## Architecture

- **Server**: FastAPI application with GPU support for model training and inference
- **Client**: Tkinter GUI for annotation, training management, and result visualization
- **Database**: PostgreSQL/PostGIS for spatial data storage
- **Deployment**: Docker containers orchestrated with Kubernetes
- **Network**: Multi-layer stack for external access (External IP → Windows nginx → WSL socat → Minikube → Kubernetes)

## Features

- Interactive manual annotation with zoom capabilities
- YOLO dataset format support
- RT-DETR model training (rtdetr-l, rtdetr-x)
- SAHI-based sliced inference for large orthomosaics
- Distributed processing with Kubernetes (2 replicas)
- Remote GUI access from external networks
- Automated deployment scripts

## Directory Structure

```
Plant_count_service_0.1/
├── server/
│   ├── main.py              # FastAPI server application
│   ├── requirements.txt     # Server dependencies
│   └── Dockerfile          # Server container
├── client/
│   ├── main.py              # Main GUI application
│   ├── annotation_gui.py    # Annotation window
│   ├── requirements.txt     # Client dependencies
│   └── Dockerfile          # Client container
├── auto_deploy/             # Automated deployment scripts
│   ├── deploy-service.sh    # Full deployment script
│   ├── restart-service.sh   # Quick restart after changes
│   ├── teardown-service.sh  # Complete teardown
│   ├── check-status.sh      # Comprehensive status check
│   ├── setup-windows-nginx.ps1  # Windows nginx configuration
│   └── README.md            # Deployment documentation
├── k8s/
│   ├── server-deployment-minikube.yaml  # Kubernetes manifests
│   ├── postgres-deployment.yaml
│   ├── persistent-volumes.yaml
│   └── secrets.yaml
├── backbones/
│   ├── rtdetr-l.pt         # RT-DETR Large backbone
│   └── rtdetr-x.pt         # RT-DETR Extra-large backbone
├── docker-compose.yml       # Local development setup
├── test_service.py          # Test script
└── README.md
```

## Prerequisites

### Server
- NVIDIA GPU with CUDA support
- Docker with NVIDIA Container Toolkit
- Kubernetes (for production deployment)
- 8GB+ GPU memory
- 16GB+ RAM

### Client
- Python 3.10+
- X11 display server (for GUI)
- Internet connection to server

## Installation

### Server Setup (Local with Docker Compose)

1. **Move backbone files to server folder**:
```bash
mkdir -p server/backbones
cp backbones/*.pt server/backbones/
```

2. **Build and start services**:
```bash
docker-compose up --build
```

The server will be available at `http://localhost:7677`

## Network Configuration Security

### Overview
This repository uses a centralized configuration approach to avoid hardcoding sensitive IP addresses and ports in the codebase.

### Files

#### IP_ports (SENSITIVE - NOT IN GIT)
This file contains actual network configuration. It is **automatically ignored by git** and should never be committed.

**Location**: Root directory of the repository  
**Status**: Must be created manually from `IP_ports.example`

#### IP_ports.example
Template file showing the structure of the configuration. Safe to commit.

**How to use**:
```bash
# Copy the example file
cp IP_ports.example IP_ports

# Edit with your actual values
nano IP_ports  # or use your preferred editor
```

#### network_config.py
Python utility module that loads configuration from `IP_ports` and provides helper functions.

**Usage in Python code**:
```python
from network_config import get_server_url, get_server_host_port

# Get server URL for client
server_url = get_server_url()

# Get host and port for server
host, port = get_server_host_port()
```

### Environment-Specific Configurations

You can maintain multiple configurations:

```bash
# Development
cp IP_ports.dev IP_ports

# Production
cp IP_ports.prod IP_ports

# Local testing
cp IP_ports.local IP_ports
```

### For New Developers

1. Clone the repository
2. Copy `IP_ports.example` to `IP_ports`
3. Fill in your network details
4. Start development

The `IP_ports` file should never be committed, keeping your configuration private.


### Server Setup (Kubernetes Production with Minikube)

**Recommended: Use automated deployment scripts** - See [auto_deploy/README.md](./auto_deploy/README.md)

```bash
# One-command deployment
./auto_deploy/deploy-service.sh

# Configure Windows nginx (PowerShell as Admin)
.\auto_deploy\setup-windows-nginx.ps1

# Check deployment status
./auto_deploy/check-status.sh
```

**Manual deployment** (if you prefer step-by-step):

1. **Start Minikube**:
```bash
minikube start --driver=docker --cpus=4 --memory=8192
```

2. **Build server image**:
```bash
docker build -t plant-count-server:latest -f server/Dockerfile .
```

3. **Load image into Minikube**:
```bash
minikube image load plant-count-server:latest
```

4. **Apply Kubernetes manifests**:
```bash
kubectl apply -f k8s/server-deployment-minikube.yaml
```

5. **Configure network access**:
```bash
# On WSL, set up port forwarding with socat
sudo apt-get install socat
socat TCP-LISTEN:7677,bind=0.0.0.0,fork,reuseaddr TCP:$(minikube ip):30677

# On Windows, configure nginx to forward to WSL IP
# Use setup-windows-nginx.ps1 script for automated configuration
```

6. **Configure router** (for external access):
   - Forward external port 7677 to Windows IP port 7677
   - Example: 93.150.189.34:7677 → 192.168.1.186:7677

7. **Verify deployment**:
```bash
kubectl get pods
kubectl get services
curl http://localhost:7677
```

The server will be accessible at multiple endpoints:
- From WSL: `http://localhost:7677`
- From Windows: `http://<wsl-ip>:7677`
- From external network: `http://93.150.189.34:7677`

### Client Setup

1. **Install dependencies**:
```bash
cd client
pip install -r requirements.txt
```

2. **Configure server URL** (if different from default):
```bash
export SERVER_URL=http://93.150.189.34:7677
# or
export SERVER_URL=http://server.sagea.com:7677
```

3. **Run client**:
```bash
python main.py
```

## Usage

### 1. Annotation

1. Enter orthomosaic URL (e.g., from Zenodo)
2. Set tile parameters:
   - Orthomosaic resolution (auto-detected from metadata)
   - Tile size in meters (default: 1.12m)
3. Select ML model (rtdetr-l or rtdetr-x)
4. Click **Annotation** button

**In Annotation Window**:
- Left-click and drag to create bounding boxes
- Right-click on a box to delete it
- Use **Zoom +** to zoom into a region
- Use **Zoom -** to return to full view
- Click **OK** to save and move to next tile
- Click **STOP** to end annotation session

**Requirements**:
- rtdetr-l: minimum 60 annotations
- rtdetr-x: minimum 100 annotations

### 2. Training

1. Ensure sufficient annotations
2. Click **Train** button
3. Monitor progress in Server Console
4. Wait for "Training completed successfully!" message

**Training Parameters**:
- Batch size: 16
- Max epochs: 200
- Early stopping patience: 15
- Precision: Mixed (FP16)

### 3. Prediction

1. After successful training, click **Predict**
2. Server processes all tiles with SAHI
3. View prediction count in console

**Prediction Parameters**:
- Slice size: 224x224 pixels
- Overlap: 25%
- Post-processing: NMS with IOS metric

### 4. Download Results

1. Click **Download** button
2. Results saved in GeoJSON format
3. Contains bounding boxes with confidence scores

## Testing

Run the test script to verify installation:

```bash
python test_service.py
```

Select mode when prompted:
- **Server mode**: Tests server endpoints and connectivity
- **Client mode**: Tests GUI dependencies and file structure

## Configuration

### Server Environment Variables

- `DB_HOST`: PostgreSQL host (default: localhost)
- `DB_PORT`: PostgreSQL port (default: 5432)
- `DB_NAME`: Database name (default: plant_count_db)
- `DB_USER`: Database user
- `DB_PASSWORD`: Database password

### Client Environment Variables

- `SERVER_URL`: Server address (default: http://93.150.189.34:7677)
- `DISPLAY`: X11 display for GUI (default: :0)

## Kubernetes Configuration

### Resource Allocation

**Server Pods** (per replica):
- Requests: 2 CPU, 4GB RAM, 1 GPU
- Limits: 4 CPU, 8GB RAM, 1 GPU
- Replicas: 2

**Database Pod**:
- Requests: 500m CPU, 1GB RAM
- Limits: 1 CPU, 2GB RAM
- Replicas: 1

### Service Exposure

- **Internal**: ClusterIP on port 7677
- **External**: LoadBalancer with IP 93.150.189.34:7677
- **NodePort**: 30677 for testing

## Troubleshooting

### Server Issues

1. **GPU not detected**:
   - Verify NVIDIA drivers: `nvidia-smi`
   - Check NVIDIA Container Toolkit installation
   - Ensure Kubernetes GPU support enabled

2. **Out of memory errors**:
   - Reduce batch size in training
   - Use smaller model (rtdetr-l instead of rtdetr-x)
   - Increase GPU memory allocation

3. **Training fails**:
   - Check backbone files exist in `/app/backbones`
   - Verify sufficient annotations
   - Check server logs: `kubectl logs <pod-name>`

### Client Issues

1. **Cannot connect to server**:
   - Verify server URL: `curl http://93.150.189.34:7677`
   - Check firewall rules
   - Ensure server is running

2. **GUI not displaying**:
   - Check X11 display: `echo $DISPLAY`
   - Verify tkinter installation: `python -m tkinter`
   - For Docker: allow X11 forwarding

3. **Annotation crashes**:
   - Ensure rasterio can open orthomosaic
   - Check available disk space
   - Verify image format is supported

## API Endpoints

### GET /
Health check endpoint

### GET /status
Returns training and prediction status

### POST /train
Trains model with provided dataset

**Request Body**:
```json
{
  "map_url": "string",
  "map_name": "string",
  "model_name": "rtdetr-l|rtdetr-x",
  "tiles_data": "json_string",
  "yolo_dataset": "json_string"
}
```

### POST /predict
Runs prediction on orthomosaic

**Request Body**:
```json
{
  "map_name": "string",
  "model_path": "string",
  "tiles_data": "json_string"
}
```

### GET /download/{filename}
Downloads prediction results

## Performance Notes

- **Training time**: 30-60 minutes (depending on dataset size and GPU)
- **Prediction time**: ~1 minute per 100 tiles (with GPU)
- **Annotation time**: ~30 seconds per tile (user-dependent)

## License

Copyright (c) 2025. All rights reserved.

## Support

For issues and questions, check the logs:
- Server logs: `kubectl logs <server-pod-name>`
- Client logs: `logs/test_*.log`
- Test script: `python test_service.py`
