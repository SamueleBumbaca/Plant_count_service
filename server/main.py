"""
FastAPI Server for Plant Count Service
Handles model training, prediction, and data management
"""
from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import uvicorn
import os
import shutil
import torch
from pathlib import Path
import logging
import json
from datetime import datetime
import asyncio
import psycopg2
from psycopg2.extras import RealDictCursor
import geopandas as gpd
from shapely.geometry import shape, box as shapely_box
from shapely.affinity import affine_transform
import rasterio
from rasterio.mask import mask as rasterio_mask
from rasterio.plot import reshape_as_image
from sahi import AutoDetectionModel
from sahi.predict import get_sliced_prediction
from ultralytics import RTDETR
import tempfile
import sys

# Load network configuration
sys.path.insert(0, str(Path(__file__).parent.parent))
try:
    from network_config import get_server_host_port
    SERVER_HOST, SERVER_PORT = get_server_host_port()
except (ImportError, FileNotFoundError):
    # Fallback to default values
    SERVER_HOST = os.getenv("SERVER_HOST", "0.0.0.0")
    SERVER_PORT = int(os.getenv("SERVER_PORT", "7677"))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Plant Count Service", version="0.1")

# Global variables
CURRENT_TRAINING_STATUS = {"status": "idle", "progress": 0, "message": ""}
CURRENT_PREDICTION_STATUS = {"status": "idle", "progress": 0, "message": ""}

# Directories
BASE_DIR = Path("/app")
DATA_DIR = BASE_DIR / "data"
MAPS_DIR = DATA_DIR / "maps"
MODELS_DIR = DATA_DIR / "models"
RESULTS_DIR = DATA_DIR / "results"
BACKBONES_DIR = BASE_DIR / "backbones"

# Create directories
for dir_path in [DATA_DIR, MAPS_DIR, MODELS_DIR, RESULTS_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)

# Database configuration
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": os.getenv("DB_PORT", "5432"),
    "database": os.getenv("DB_NAME", "plant_count_db"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", "postgres")
}


class TrainRequest(BaseModel):
    map_url: str
    map_name: str
    model_name: str
    annotated_tiles: List[Dict[str, Any]]  # JSON string of tiles database
    yolo_dataset: Dict[str, Any]  # JSON string of YOLO dataset


class PredictRequest(BaseModel):
    map_name: str
    map_url: Optional[str] = None  # Optional: download if not exists
    model_path: str
    tiles_data: List[Dict[str, Any]]  # JSON string of tiles database


def get_db_connection():
    """Create database connection"""
    return psycopg2.connect(**DB_CONFIG)


def download_map(url: str, destination: Path) -> Path:
    """Download orthomosaic from URL with retry logic"""
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    
    logger.info(f"Downloading map from {url}")
    
    # Create session with retry strategy
    session = requests.Session()
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    
    # Use session to handle redirects with extended timeout
    # timeout=(connect_timeout, read_timeout) - read timeout is per chunk
    response = session.get(url, stream=True, allow_redirects=True, timeout=(60, 600))
    response.raise_for_status()
    
    # Get expected file size if available
    total_size = int(response.headers.get('content-length', 0))
    logger.info(f"Expected file size: {total_size} bytes ({total_size / 1024 / 1024:.2f} MB)")
    
    # Write the file with larger chunks and progress tracking
    bytes_downloaded = 0
    last_log_mb = 0
    
    try:
        with open(destination, 'wb') as f:
            for chunk in response.iter_content(chunk_size=2*1024*1024):  # 2MB chunks
                if chunk:
                    f.write(chunk)
                    bytes_downloaded += len(chunk)
                    current_mb = bytes_downloaded / 1024 / 1024
                    # Log every 10MB
                    if int(current_mb / 10) > last_log_mb:
                        last_log_mb = int(current_mb / 10)
                        progress = (bytes_downloaded / total_size * 100) if total_size > 0 else 0
                        logger.info(f"Downloaded {current_mb:.2f} MB ({progress:.1f}%)")
    except Exception as e:
        logger.error(f"Download failed: {str(e)}")
        if destination.exists():
            destination.unlink()  # Delete partial file
        raise
    finally:
        session.close()
    
    actual_size = destination.stat().st_size
    logger.info(f"Map downloaded successfully to {destination} ({actual_size} bytes / {actual_size / 1024 / 1024:.2f} MB)")
    
    # Verify download completed
    if total_size > 0 and actual_size != total_size:
        logger.error(f"Download incomplete! Expected {total_size} bytes, got {actual_size} bytes")
        destination.unlink()  # Delete incomplete file
        raise Exception(f"Download incomplete: expected {total_size} bytes, got {actual_size} bytes")
    
    logger.info(f"Download verification passed: {actual_size} bytes")
    return destination


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "service": "Plant Count Service",
        "version": "0.1",
        "status": "running",
        "gpu_available": torch.cuda.is_available()
    }


@app.get("/status")
async def get_status():
    """Get current training and prediction status"""
    return {
        "training": CURRENT_TRAINING_STATUS,
        "prediction": CURRENT_PREDICTION_STATUS
    }


@app.post("/train")
async def train_model(request: TrainRequest, background_tasks: BackgroundTasks):
    """Train model with provided dataset"""
    global CURRENT_TRAINING_STATUS
    
    try:
        CURRENT_TRAINING_STATUS = {"status": "starting", "progress": 0, "message": "Initializing training..."}
        
        # Extract clean filename from URL (remove query parameters)
        clean_filename = Path(request.map_url.split('?')[0]).name
        map_path = MAPS_DIR / clean_filename
        
        # Download map if not exists (run in thread to not block health checks)
        if not map_path.exists():
            CURRENT_TRAINING_STATUS["message"] = "Downloading map..."
            logger.info(f"Starting download of {request.map_url}")
            await asyncio.to_thread(download_map, request.map_url, map_path)
            logger.info(f"Download completed, file exists: {map_path.exists()}")
        else:
            logger.info(f"Map already exists at {map_path}, skipping download")
        
        logger.info("Setting progress to 10% and preparing dataset...")
        CURRENT_TRAINING_STATUS["progress"] = 10
        CURRENT_TRAINING_STATUS["message"] = "Preparing dataset..."
        logger.info("Status updated successfully")
        
        # Get tiles data and YOLO dataset (already parsed by Pydantic)
        tiles_data = request.annotated_tiles
        yolo_dataset = request.yolo_dataset
        
        # Create training dataset directory
        dataset_name = f"dataset_{request.map_name.split('.')[0]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        dataset_dir = DATA_DIR / dataset_name
        train_images_dir = dataset_dir / "images" / "train"
        train_labels_dir = dataset_dir / "labels" / "train"
        val_images_dir = dataset_dir / "images" / "val"
        val_labels_dir = dataset_dir / "labels" / "val"
        
        for d in [train_images_dir, train_labels_dir, val_images_dir, val_labels_dir]:
            d.mkdir(parents=True, exist_ok=True)
        
        CURRENT_TRAINING_STATUS["progress"] = 20
        CURRENT_TRAINING_STATUS["message"] = "Creating training images..."
        
        # Create training/validation split (80/20)
        tile_ids = list(yolo_dataset.keys())
        split_idx = int(len(tile_ids) * 0.8)
        train_ids = tile_ids[:split_idx]
        val_ids = tile_ids[split_idx:]
        
        # Generate training images
        with rasterio.open(map_path) as src:
            for i, tile_id in enumerate(train_ids):
                tile_geom_dict = next(t for t in tiles_data if t['id'] == tile_id)['geometry']
                tile_geom = shape(tile_geom_dict)  # Convert dict to Shapely geometry
                out_image, out_transform = rasterio_mask(src, [tile_geom], crop=True)
                
                # Save image
                img_path = train_images_dir / f"tile_{tile_id}.tif"
                with rasterio.open(
                    img_path, 'w',
                    driver='GTiff',
                    height=out_image.shape[1],
                    width=out_image.shape[2],
                    count=out_image.shape[0],
                    dtype=out_image.dtype,
                    crs=src.crs,
                    transform=out_transform
                ) as dst:
                    dst.write(out_image)
                
                # Save YOLO label
                label_path = train_labels_dir / f"tile_{tile_id}.txt"
                with open(label_path, 'w') as f:
                    for bbox in yolo_dataset[tile_id]['bboxes']:
                        # bbox format: class x_center y_center width height (normalized)
                        f.write(f"0 {bbox[0]} {bbox[1]} {bbox[2]} {bbox[3]}\n")
                
                progress = 20 + int((i / len(train_ids)) * 30)
                CURRENT_TRAINING_STATUS["progress"] = progress
        
        # Generate validation images
        with rasterio.open(map_path) as src:
            for i, tile_id in enumerate(val_ids):
                tile_geom_dict = next(t for t in tiles_data if t['id'] == tile_id)['geometry']
                tile_geom = shape(tile_geom_dict)  # Convert dict to Shapely geometry
                out_image, out_transform = rasterio_mask(src, [tile_geom], crop=True)
                
                img_path = val_images_dir / f"tile_{tile_id}.tif"
                with rasterio.open(
                    img_path, 'w',
                    driver='GTiff',
                    height=out_image.shape[1],
                    width=out_image.shape[2],
                    count=out_image.shape[0],
                    dtype=out_image.dtype,
                    crs=src.crs,
                    transform=out_transform
                ) as dst:
                    dst.write(out_image)
                
                label_path = val_labels_dir / f"tile_{tile_id}.txt"
                with open(label_path, 'w') as f:
                    for bbox in yolo_dataset[tile_id]['bboxes']:
                        f.write(f"0 {bbox[0]} {bbox[1]} {bbox[2]} {bbox[3]}\n")
        
        CURRENT_TRAINING_STATUS["progress"] = 50
        CURRENT_TRAINING_STATUS["message"] = "Creating dataset YAML..."
        
        # Create dataset.yaml
        yaml_content = f"""
path: {dataset_dir}
train: images/train
val: images/val

nc: 1
names: ['plant']
"""
        yaml_path = dataset_dir / "dataset.yaml"
        with open(yaml_path, 'w') as f:
            f.write(yaml_content)
        
        CURRENT_TRAINING_STATUS["progress"] = 60
        CURRENT_TRAINING_STATUS["message"] = "Loading model..."
        
        # Load model backbone
        backbone_path = BACKBONES_DIR / f"{request.model_name}.pt"
        if not backbone_path.exists():
            raise HTTPException(status_code=404, detail=f"Model backbone {request.model_name}.pt not found")
        
        model = RTDETR(backbone_path)
        
        CURRENT_TRAINING_STATUS["progress"] = 70
        CURRENT_TRAINING_STATUS["message"] = "Training model..."
        
        # Train model
        results = model.train(
            data=str(yaml_path),
            epochs=200,
            batch=16,
            patience=15,
            amp=True,  # mixed precision
            device=0 if torch.cuda.is_available() else 'cpu',
            project=str(MODELS_DIR),
            name=f"{request.map_name.split('.')[0]}_{request.model_name}",
            exist_ok=True
        )
        
        CURRENT_TRAINING_STATUS["progress"] = 100
        CURRENT_TRAINING_STATUS["status"] = "completed"
        CURRENT_TRAINING_STATUS["message"] = "Training completed successfully!"
        
        # Get the best model path
        best_model_path = MODELS_DIR / f"{request.map_name.split('.')[0]}_{request.model_name}" / "weights" / "best.pt"
        
        return {
            "status": "success",
            "message": "Training completed",
            "model_path": str(best_model_path)
        }
    
    except Exception as e:
        import traceback
        error_msg = str(e) if str(e) else repr(e)
        logger.error(f"Training error: {error_msg}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        CURRENT_TRAINING_STATUS = {"status": "error", "progress": 0, "message": error_msg}
        raise HTTPException(status_code=500, detail=error_msg)


@app.post("/predict")
async def predict(request: PredictRequest):
    """Run prediction on map using trained model"""
    global CURRENT_PREDICTION_STATUS
    
    try:
        CURRENT_PREDICTION_STATUS = {"status": "running", "progress": 0, "message": "Loading model..."}
        
        # Load model
        detection_model = AutoDetectionModel.from_pretrained(
            model_type='rtdetr',
            model_path=request.model_path,
            confidence_threshold=0.3,
            device="cuda:0" if torch.cuda.is_available() else "cpu",
        )
        
        CURRENT_PREDICTION_STATUS["progress"] = 10
        CURRENT_PREDICTION_STATUS["message"] = "Loading tiles..."
        
        # Get tiles data (already parsed by Pydantic)
        tiles_data = request.tiles_data
        
        # Load map (use clean filename if map_url provided, otherwise use map_name)
        if request.map_url:
            clean_filename = Path(request.map_url.split('?')[0]).name
            map_path = MAPS_DIR / clean_filename
            # Download if not exists (run in thread to not block health checks)
            if not map_path.exists():
                CURRENT_PREDICTION_STATUS["message"] = "Downloading map..."
                await asyncio.to_thread(download_map, request.map_url, map_path)
        else:
            map_path = MAPS_DIR / request.map_name
        
        CURRENT_PREDICTION_STATUS["progress"] = 20
        CURRENT_PREDICTION_STATUS["message"] = "Running predictions..."
        
        # Initialize results
        predictions = []
        
        # Process each tile
        for i, tile in enumerate(tiles_data):
            tile_id = tile['id']
            tile_geom = shape(tile['geometry'])
            bounds = tile_geom.bounds
            
            # Load raster tile
            with rasterio.open(map_path) as src:
                out_image, out_transform = rasterio_mask(src, [tile_geom], crop=True)
                crs = src.crs
            
            image = reshape_as_image(out_image)
            if image.shape[2] == 4:
                image = image[:, :, :3]
            
            # Get prediction
            result = get_sliced_prediction(
                image,
                detection_model,
                slice_height=224,
                slice_width=224,
                overlap_height_ratio=0.25,
                overlap_width_ratio=0.25,
                postprocess_type='NMS',
                postprocess_match_metric="IOS",
                postprocess_match_threshold=0.5,
                postprocess_class_agnostic=False,
                verbose=0,
            )
            
            # Process predictions
            boxes = [obj.bbox.to_xyxy() for obj in result.object_prediction_list]
            scores = [obj.score.value for obj in result.object_prediction_list]
            
            # Project to geographic coordinates
            minx, miny, maxx, maxy = bounds
            image_width = image.shape[1]
            image_height = image.shape[0]
            tile_width = maxx - minx
            tile_height = maxy - miny
            scale_x = tile_width / image_width
            scale_y = tile_height / image_height
            transformation_matrix = [scale_x, 0, 0, -scale_y, minx, maxy]
            
            for box, score in zip(boxes, scores):
                xmin, ymin, xmax, ymax = box
                
                # Transform to geographic coordinates
                from shapely.geometry import Point
                p1 = Point(xmin, ymin)
                p2 = Point(xmax, ymax)
                p1_geo = affine_transform(p1, transformation_matrix)
                p2_geo = affine_transform(p2, transformation_matrix)
                
                geo_box = shapely_box(p1_geo.x, p1_geo.y, p2_geo.x, p2_geo.y)
                
                predictions.append({
                    'geometry': geo_box.__geo_interface__,
                    'score': score,
                    'tile_id': tile_id
                })
            
            progress = 20 + int((i / len(tiles_data)) * 70)
            CURRENT_PREDICTION_STATUS["progress"] = progress
        
        CURRENT_PREDICTION_STATUS["progress"] = 90
        CURRENT_PREDICTION_STATUS["message"] = "Saving results..."
        
        # Save results
        result_name = f"predictions_{request.map_name.split('.')[0]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        result_path = RESULTS_DIR / result_name
        
        with open(result_path, 'w') as f:
            json.dump(predictions, f)
        
        CURRENT_PREDICTION_STATUS = {
            "status": "completed",
            "progress": 100,
            "message": "Prediction completed!",
            "result_path": str(result_path),
            "count": len(predictions)
        }
        
        return {
            "status": "success",
            "predictions_count": len(predictions),
            "result_file": result_name
        }
    
    except Exception as e:
        logger.error(f"Prediction error: {str(e)}")
        CURRENT_PREDICTION_STATUS = {"status": "error", "progress": 0, "message": str(e)}
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/download/{filename}")
async def download_result(filename: str):
    """Download prediction results"""
    file_path = RESULTS_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(path=file_path, filename=filename, media_type='application/json')


if __name__ == "__main__":
    uvicorn.run(app, host=SERVER_HOST, port=SERVER_PORT)
