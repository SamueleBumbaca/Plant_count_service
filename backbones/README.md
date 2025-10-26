# Model Backbones

This directory contains pre-trained model weights for RT-DETR and YOLO models.

## Required Files

Due to GitHub's file size limitations, model backbone files are not included in the repository. You need to download them separately:

### RT-DETR Models (Recommended)
- **rtdetr-l.pt** (63 MB) - RT-DETR Large model
  - Download from: https://github.com/ultralytics/assets/releases/download/v8.1.0/rtdetr-l.pt
  
- **rtdetr-x.pt** (129 MB) - RT-DETR Extra-Large model  
  - Download from: https://github.com/ultralytics/assets/releases/download/v8.1.0/rtdetr-x.pt

### YOLO Models (Alternative)
- **yolov8n.pt** (6 MB) - YOLOv8 Nano model
  - Download from: https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt

- **yolov5nu.pt** - YOLOv5 Nano-U model
  - Download from Ultralytics releases

- **yolov5su.pt** - YOLOv5 Small-U model
  - Download from Ultralytics releases

## Download Script

You can download all required backbones using:

```bash
cd backbones

# RT-DETR models (recommended for plant detection)
wget https://github.com/ultralytics/assets/releases/download/v8.1.0/rtdetr-l.pt
wget https://github.com/ultralytics/assets/releases/download/v8.1.0/rtdetr-x.pt

# YOLOv8 (optional)
wget https://github.com/ultralytics/assets/releases/download/v8.1.0/yolov8n.pt
```

## Model Selection Guide

- **rtdetr-x.pt**: Best accuracy, requires 100+ annotations, slower training
- **rtdetr-l.pt**: Good balance, requires 60+ annotations, recommended
- **yolov8n.pt**: Faster training, lower accuracy, good for testing

## Automatic Download

The Docker container will attempt to download missing backbones automatically on first run. However, manual download is recommended for faster startup.
