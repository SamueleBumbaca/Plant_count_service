"""
Client GUI Application for Plant Count Service
Main window with all controls and configuration
"""
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import requests
import json
import os
from pathlib import Path
import rasterio
from rasterio.crs import CRS
import geopandas as gpd
from shapely.geometry import box as shapely_box, shape
import psycopg2
from psycopg2.extras import RealDictCursor
import urllib.request
from annotation_gui import AnnotationWindow
import threading
from datetime import datetime
import sys

# Add parent directory to path to import network_config
sys.path.insert(0, str(Path(__file__).parent.parent))
try:
    from network_config import get_server_url
    SERVER_URL = get_server_url()
except (ImportError, FileNotFoundError):
    # Fallback if network_config not available or IP_ports not found
    SERVER_URL = os.getenv("SERVER_URL", "http://localhost:7677")

# Configuration
DATA_DIR = Path("data")
MAPS_DIR = DATA_DIR / "maps"
DATASETS_DIR = DATA_DIR / "datasets"
TILES_DIR = DATA_DIR / "tiles"
LOG_FILE = DATA_DIR / f"client_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"

# Create directories
for d in [DATA_DIR, MAPS_DIR, DATASETS_DIR, TILES_DIR]:
    d.mkdir(parents=True, exist_ok=True)


class PlantCountGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Plant Count Service - Client")
        self.root.geometry("1200x800")
        
        # Variables
        self.map_url = tk.StringVar()
        self.ortho_resolution = tk.StringVar()
        self.tile_size = tk.StringVar(value="1.12")
        self.model_name = tk.StringVar(value="rtdetr-l")
        self.yolo_database_ids = 0
        self.training_completed = False
        
        # Data storage
        self.tiles_db = None
        self.yolo_dataset = {}
        self.current_map_path = None
        self.trained_model_path = None
        
        self._create_ui()
        
        # Log client startup
        self.log_console("=" * 60)
        self.log_console("Plant Count Service Client Started")
        self.log_console(f"Server URL: {SERVER_URL}")
        self.log_console(f"Log file: {LOG_FILE}")
        self.log_console("=" * 60)
    
    def _create_ui(self):
        """Create the main UI"""
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(9, weight=1)
        
        # Left column - Instructions
        self._create_instructions(main_frame)
        
        # Right column - Controls
        row = 0
        
        # 1. Map URL input
        ttk.Label(main_frame, text="Map URL:", font=('Arial', 10, 'bold')).grid(
            row=row, column=1, sticky=tk.W, pady=5
        )
        row += 1
        map_entry = ttk.Entry(main_frame, textvariable=self.map_url, width=60)
        map_entry.grid(row=row, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        row += 1
        
        # 2. Tile parameters
        ttk.Label(main_frame, text="Tile Parameters:", font=('Arial', 10, 'bold')).grid(
            row=row, column=1, sticky=tk.W, pady=5
        )
        row += 1
        
        params_frame = ttk.Frame(main_frame)
        params_frame.grid(row=row, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(params_frame, text="Orthomosaic Resolution (m):").grid(row=0, column=0, sticky=tk.W, padx=5)
        ttk.Entry(params_frame, textvariable=self.ortho_resolution, width=15).grid(row=0, column=1, sticky=tk.W, padx=5)
        
        ttk.Label(params_frame, text="Tile Size (m):").grid(row=0, column=2, sticky=tk.W, padx=5)
        ttk.Entry(params_frame, textvariable=self.tile_size, width=15).grid(row=0, column=3, sticky=tk.W, padx=5)
        row += 1
        
        # 3. Model selection
        ttk.Label(main_frame, text="ML-Object Detection Model:", font=('Arial', 10, 'bold')).grid(
            row=row, column=1, sticky=tk.W, pady=5
        )
        row += 1
        
        model_frame = ttk.Frame(main_frame)
        model_frame.grid(row=row, column=1, sticky=tk.W, pady=5)
        
        ttk.Radiobutton(model_frame, text="rtdetr-l", variable=self.model_name, value="rtdetr-l").grid(row=0, column=0, padx=5)
        ttk.Radiobutton(model_frame, text="rtdetr-x", variable=self.model_name, value="rtdetr-x").grid(row=0, column=1, padx=5)
        row += 1
        
        # 4. Annotation button
        self.annotate_btn = ttk.Button(main_frame, text="Annotation", command=self.start_annotation, state=tk.DISABLED)
        self.annotate_btn.grid(row=row, column=1, sticky=tk.W, pady=10)
        row += 1
        
        # 5. Annotations count
        self.annotations_label = ttk.Label(main_frame, text="Annotations: 0", font=('Arial', 10))
        self.annotations_label.grid(row=row, column=1, sticky=tk.W, pady=5)
        row += 1
        
        # 6. Train button
        self.train_btn = ttk.Button(main_frame, text="Train", command=self.start_training, state=tk.DISABLED)
        self.train_btn.grid(row=row, column=1, sticky=tk.W, pady=10)
        row += 1
        
        # 7. Predict button
        self.predict_btn = ttk.Button(main_frame, text="Predict", command=self.start_prediction, state=tk.DISABLED)
        self.predict_btn.grid(row=row, column=1, sticky=tk.W, pady=10)
        row += 1
        
        # 8. Download button
        self.download_btn = ttk.Button(main_frame, text="Download", command=self.download_results, state=tk.DISABLED)
        self.download_btn.grid(row=row, column=1, sticky=tk.W, pady=10)
        row += 1
        
        # 9. Server console
        ttk.Label(main_frame, text="Server Console:", font=('Arial', 10, 'bold')).grid(
            row=row, column=1, sticky=tk.W, pady=5
        )
        row += 1
        
        self.console = scrolledtext.ScrolledText(main_frame, height=15, width=80, state=tk.DISABLED)
        self.console.grid(row=row, column=1, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        
        # Bind validation
        self.map_url.trace_add('write', self._validate_inputs)
        self.ortho_resolution.trace_add('write', self._validate_inputs)
        self.tile_size.trace_add('write', self._validate_inputs)
    
    def _create_instructions(self, parent):
        """Create instructions panel on the left"""
        instructions_frame = ttk.LabelFrame(parent, text="Instructions", padding="10")
        instructions_frame.grid(row=0, column=0, rowspan=12, sticky=(tk.W, tk.E, tk.N, tk.S), padx=10)
        
        instructions_text = """
PLANT COUNT SERVICE - USER GUIDE

This application allows you to annotate,
train, and predict plant locations from
orthomosaic imagery.

WORKFLOW:

1. MAP INPUT
   Enter the URL to your orthomosaic
   image (e.g., .tif file from Zenodo)

2. TILE PARAMETERS
   - Set orthomosaic resolution
   - Define tile size (default: 1.12m)

3. MODEL SELECTION
   Choose between:
   - rtdetr-l (requires 60+ annotations)
   - rtdetr-x (requires 100+ annotations)

4. ANNOTATION
   - Manually annotate plants in tiles
   - Draw bounding boxes around plants
   - Continue until sufficient data
   - Use Zoom +/- for detailed work

5. TRAIN
   - Upload data to server
   - Train the selected model
   - Monitor progress in console

6. PREDICT
   - Run inference on full map
   - Server processes all tiles
   - View prediction count

7. DOWNLOAD
   - Download prediction results
   - Results in GeoJSON format

TIPS:
- Ensure good internet connection
- More annotations = better results
- Monitor server console for status
- Training may take 30-60 minutes
        """
        
        text_widget = tk.Text(instructions_frame, wrap=tk.WORD, width=35, height=40)
        text_widget.insert(1.0, instructions_text)
        text_widget.config(state=tk.DISABLED)
        text_widget.pack(fill=tk.BOTH, expand=True)
    
    def _validate_inputs(self, *args):
        """Validate inputs and enable/disable buttons"""
        if (self.map_url.get() and 
            self.ortho_resolution.get() and 
            self.tile_size.get()):
            self.annotate_btn.config(state=tk.NORMAL)
        else:
            self.annotate_btn.config(state=tk.DISABLED)
        
        # Update train button based on annotations
        min_annotations = 60 if self.model_name.get() == "rtdetr-l" else 100
        if self.yolo_database_ids >= min_annotations:
            self.train_btn.config(state=tk.NORMAL)
        else:
            self.train_btn.config(state=tk.DISABLED)
        
        # Update predict button based on training
        if self.training_completed:
            self.predict_btn.config(state=tk.NORMAL)
    
    def log_console(self, message):
        """Log message to console and file"""
        # Add timestamp
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_entry = f"[{timestamp}] {message}"
        
        # Write to GUI console
        self.console.config(state=tk.NORMAL)
        self.console.insert(tk.END, f"{message}\n")
        self.console.see(tk.END)
        self.console.config(state=tk.DISABLED)
        
        # Write to log file
        try:
            with open(LOG_FILE, 'a', encoding='utf-8') as f:
                f.write(f"{log_entry}\n")
        except Exception as e:
            print(f"Error writing to log file: {e}")
    
    def start_annotation(self):
        """Start annotation process"""
        self.log_console("Starting annotation process...")
        
        # Create loading window
        loading = tk.Toplevel(self.root)
        loading.title("Loading")
        loading.geometry("400x100")
        ttk.Label(loading, text="Preparing annotation environment...").pack(pady=10)
        progress = ttk.Progressbar(loading, mode='indeterminate')
        progress.pack(pady=10, padx=20, fill=tk.X)
        progress.start()
        
        def prepare_annotation():
            try:
                # Download map if not exists
                # Extract clean filename from URL (remove query parameters)
                url = self.map_url.get()
                map_filename = Path(url.split('?')[0]).name
                map_path = MAPS_DIR / map_filename
                
                if not map_path.exists():
                    self.log_console(f"Downloading map from {url}...")
                    urllib.request.urlretrieve(url, map_path)
                    self.log_console("Map downloaded successfully")
                
                self.current_map_path = map_path
                
                # Get map extent
                with rasterio.open(map_path) as src:
                    bounds = src.bounds
                    crs = src.crs
                    
                    # Auto-fill resolution if empty
                    if not self.ortho_resolution.get():
                        res = src.res[0]  # Assuming square pixels
                        self.ortho_resolution.set(str(res))
                
                # Create tiles grid
                tiles_file = TILES_DIR / f"tiles_{map_filename.split('.')[0]}.json"
                
                if not tiles_file.exists() or not hasattr(self, 'tiles_db') or self.tiles_db is None:
                    self.log_console("Creating tile grid...")
                    tile_size_m = float(self.tile_size.get())
                    tiles = []
                    tile_id = 0
                    
                    minx, miny, maxx, maxy = bounds.left, bounds.bottom, bounds.right, bounds.top
                    
                    x = minx
                    while x < maxx:
                        y = miny
                        while y < maxy:
                            tile_geom = shapely_box(x, y, min(x + tile_size_m, maxx), min(y + tile_size_m, maxy))
                            tiles.append({
                                'id': tile_id,
                                'geometry': tile_geom.__geo_interface__
                            })
                            tile_id += 1
                            y += tile_size_m
                        x += tile_size_m
                    
                    self.tiles_db = tiles
                    
                    # Save tiles
                    with open(tiles_file, 'w') as f:
                        json.dump(tiles, f)
                    
                    self.log_console(f"Created {len(tiles)} tiles")
                
                # Load or create YOLO dataset
                dataset_file = DATASETS_DIR / f"dataset_{map_filename.split('.')[0]}.json"
                if dataset_file.exists():
                    with open(dataset_file, 'r') as f:
                        self.yolo_dataset = json.load(f)
                    self.yolo_database_ids = len(self.yolo_dataset)
                    self.log_console(f"Loaded existing dataset with {self.yolo_database_ids} annotations")
                else:
                    self.yolo_dataset = {}
                    self.yolo_database_ids = 0
                
                loading.destroy()
                
                # Open annotation window
                self.open_annotation_window()
                
            except Exception as e:
                loading.destroy()
                messagebox.showerror("Error", f"Failed to prepare annotation: {str(e)}")
                self.log_console(f"Error: {str(e)}")
        
        # Run in thread
        thread = threading.Thread(target=prepare_annotation)
        thread.start()
    
    def open_annotation_window(self):
        """Open the annotation window"""
        annotation_window = AnnotationWindow(
            self.root,
            self.current_map_path,
            self.tiles_db,
            self.yolo_dataset,
            self.on_annotation_complete
        )
    
    def on_annotation_complete(self, yolo_dataset):
        """Callback when annotation is complete"""
        self.yolo_dataset = yolo_dataset
        self.yolo_database_ids = len(yolo_dataset)
        
        # Save dataset
        map_filename = Path(self.current_map_path).name
        dataset_file = DATASETS_DIR / f"dataset_{map_filename.split('.')[0]}.json"
        with open(dataset_file, 'w') as f:
            json.dump(yolo_dataset, f)
        
        # Update UI
        min_annotations = 60 if self.model_name.get() == "rtdetr-l" else 100
        if self.yolo_database_ids < min_annotations:
            warning = f", please annotate more than {min_annotations} images"
            if self.model_name.get() == "rtdetr-x" and self.yolo_database_ids >= 60:
                warning += " or change 'ML-Object Detection Model' to rtdetr-l"
            self.annotations_label.config(text=f"Annotations: {self.yolo_database_ids}{warning}")
        else:
            self.annotations_label.config(text=f"Annotations: {self.yolo_database_ids}")
        
        self._validate_inputs()
        self.log_console(f"Annotation completed. Total annotations: {self.yolo_database_ids}")

    def start_training(self):
        """Start training process"""
        self.log_console("Starting training process...")
    
        map_filename = Path(self.current_map_path).name
    
        # Filter tiles_db to only include annotated tiles
        annotated_tile_ids = [int(tid) for tid in self.yolo_dataset.keys()]
        annotated_tiles = [tile for tile in self.tiles_db if tile['id'] in annotated_tile_ids]
    
        def train():
            try:
                payload = {
                    "map_url": self.map_url.get(),
                    "map_name": map_filename,
                    "model_name": self.model_name.get(),
                    "annotated_tiles": annotated_tiles,  # Send as list, not JSON string
                    "yolo_dataset": self.yolo_dataset  # Send as dict, not JSON string
                }
            
                self.log_console(f"Sending {len(annotated_tiles)} annotated tiles to server...")
                self.log_console("Sending training request to server...")
                response = requests.post(f"{SERVER_URL}/train", json=payload, timeout=3600)

                if response.status_code == 200:
                    result = response.json()
                    self.trained_model_path = result['model_path']
                    self.training_completed = True
                    self.log_console("Training completed successfully!")
                    self.log_console(f"Model saved at: {self.trained_model_path}")
                    self._validate_inputs()
                else:
                    self.log_console(f"Training failed: {response.text}")
                    
            except Exception as e:
                self.log_console(f"Training error: {str(e)}")
        
        # Run in thread
        thread = threading.Thread(target=train)
        thread.start()
        
        # Monitor status
        self.monitor_training()
    
    def monitor_training(self):
        """Monitor training progress"""
        try:
            response = requests.get(f"{SERVER_URL}/status")
            if response.status_code == 200:
                status = response.json()
                training_status = status['training']
                
                if training_status['status'] != 'idle':
                    message = f"Training: {training_status['progress']}% - {training_status['message']}"
                    self.log_console(message)
                    
                    if training_status['status'] not in ['completed', 'error']:
                        self.root.after(2000, self.monitor_training)
        except:
            pass
    
    def start_prediction(self):
        """Start prediction process"""
        self.log_console("Starting prediction...")
        
        # Use clean filename (without query parameters)
        url = self.map_url.get()
        map_filename = Path(url.split('?')[0]).name
        
        def predict():
            try:
                payload = {
                    "map_name": map_filename,
                    "map_url": url,  # Send URL so server can download if needed
                    "model_path": self.trained_model_path,
                    "tiles_data": self.tiles_db  # Send as list, not JSON string
                }
                
                self.log_console("Sending prediction request to server...")
                response = requests.post(f"{SERVER_URL}/predict", json=payload, timeout=7200)
                
                if response.status_code == 200:
                    result = response.json()
                    self.prediction_file = result['result_file']
                    self.log_console(f"Prediction completed! Found {result['predictions_count']} plants")
                    self.download_btn.config(state=tk.NORMAL)
                else:
                    self.log_console(f"Prediction failed: {response.text}")
                    
            except Exception as e:
                self.log_console(f"Prediction error: {str(e)}")
        
        thread = threading.Thread(target=predict)
        thread.start()
        
        # Monitor status
        self.monitor_prediction()
    
    def monitor_prediction(self):
        """Monitor prediction progress"""
        try:
            response = requests.get(f"{SERVER_URL}/status")
            if response.status_code == 200:
                status = response.json()
                pred_status = status['prediction']
                
                if pred_status['status'] != 'idle':
                    message = f"Prediction: {pred_status['progress']}% - {pred_status['message']}"
                    self.log_console(message)
                    
                    if pred_status['status'] not in ['completed', 'error']:
                        self.root.after(2000, self.monitor_prediction)
        except:
            pass
    
    def download_results(self):
        """Download prediction results"""
        try:
            self.log_console(f"Downloading results: {self.prediction_file}")
            
            response = requests.get(f"{SERVER_URL}/download/{self.prediction_file}")
            
            if response.status_code == 200:
                output_path = DATA_DIR / self.prediction_file
                with open(output_path, 'wb') as f:
                    f.write(response.content)
                
                self.log_console(f"Results saved to: {output_path}")
                messagebox.showinfo("Success", f"Results downloaded to:\n{output_path}")
            else:
                self.log_console("Download failed")
                
        except Exception as e:
            self.log_console(f"Download error: {str(e)}")


def main():
    root = tk.Tk()
    app = PlantCountGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
