#!/bin/bash

# Download Model Backbones Script
# Downloads pre-trained weights for RT-DETR and YOLO models

set -e

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

echo "=================================================="
echo "  Downloading Model Backbone Files"
echo "=================================================="
echo ""

# Function to download with progress
download_file() {
    local url=$1
    local filename=$2
    
    if [ -f "$filename" ]; then
        echo "✓ $filename already exists, skipping"
        return 0
    fi
    
    echo "Downloading $filename..."
    if command -v wget > /dev/null 2>&1; then
        wget -q --show-progress "$url" -O "$filename"
    elif command -v curl > /dev/null 2>&1; then
        curl -L --progress-bar "$url" -o "$filename"
    else
        echo "Error: Neither wget nor curl found. Please install one of them."
        exit 1
    fi
    echo "✓ Downloaded $filename"
}

# RT-DETR models (recommended)
echo "Downloading RT-DETR models..."
download_file "https://github.com/ultralytics/assets/releases/download/v8.1.0/rtdetr-l.pt" "rtdetr-l.pt"
download_file "https://github.com/ultralytics/assets/releases/download/v8.1.0/rtdetr-x.pt" "rtdetr-x.pt"

# YOLOv8 (optional, smaller for testing)
#echo ""
#echo "Downloading YOLOv8 model..."
#download_file "https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt" "yolov8n.pt"

# YOLOv5 (optional)
#echo ""
#echo "Downloading YOLOv5 models (optional)..."
#download_file "https://github.com/ultralytics/assets/releases/download/v0.0.0/yolov5nu.pt" "yolov5nu.pt" || echo "⚠ yolov5nu.pt download failed (optional)"
#download_file "https://github.com/ultralytics/assets/releases/download/v0.0.0/yolov5su.pt" "yolov5su.pt" || echo "⚠ yolov5su.pt download failed (optional)"

echo ""
echo "=================================================="
echo "  Download Complete!"
echo "=================================================="
echo ""
echo "Downloaded backbones:"
ls -lh *.pt 2>/dev/null || echo "No .pt files found"
echo ""
echo "Models are ready to use. Start the service with:"
echo "  docker compose up -d"
