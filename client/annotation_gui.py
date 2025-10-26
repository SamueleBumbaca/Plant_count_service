"""
Annotation GUI Window
Handles interactive bounding box annotation with zoom functionality
"""
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk, ImageDraw
import rasterio
from rasterio.mask import mask as rasterio_mask
from shapely.geometry import shape, box as shapely_box
import numpy as np
import random


class AnnotationWindow:
    def __init__(self, parent, map_path, tiles_db, yolo_dataset, callback):
        self.parent = parent
        self.map_path = map_path
        self.tiles_db = tiles_db
        self.yolo_dataset = yolo_dataset
        self.callback = callback
        
        # Create window
        self.window = tk.Toplevel(parent)
        self.window.title("Plant Annotation")
        self.window.geometry("1400x900")
        
        # State variables
        self.current_tile_id = None
        self.current_image = None
        self.current_image_pil = None
        self.photo_image = None
        self.bboxes = []  # List of bboxes in original tile coordinates
        self.is_drawing = False
        self.start_x = None
        self.start_y = None
        self.current_rect = None
        self.is_zoomed = False
        self.zoom_transform = None
        self.inverse_transform = None
        self.display_transform = None
        self.inverse_display_transform = None
        
        self._create_ui()
        self._load_next_tile()
    
    def _create_ui(self):
        """Create annotation UI"""
        # Main container
        main_frame = ttk.Frame(self.window, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Left panel - Instructions
        left_frame = ttk.LabelFrame(main_frame, text="Instructions", padding="10")
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=5)
        
        instructions = """
ANNOTATION INSTRUCTIONS

1. LEFT CLICK and DRAG to draw
   a bounding box around each
   plant

2. RIGHT CLICK on a bounding
   box to delete it

3. Use ZOOM + to zoom into
   a region for detailed
   annotation

4. Use ZOOM - to return to
   full tile view

5. Click OK when finished
   with current tile

6. Click STOP to end
   annotation session

TIPS:
- Annotate all visible plants
- Make boxes tight around plants
- Delete mistakes with right-click
- Use zoom for small plants
- Be consistent across tiles
        """
        
        inst_text = tk.Text(left_frame, wrap=tk.WORD, width=30, height=30)
        inst_text.insert(1.0, instructions)
        inst_text.config(state=tk.DISABLED)
        inst_text.pack()
        
        # Center panel - Image canvas
        center_frame = ttk.Frame(main_frame)
        center_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        
        # Progress label
        self.progress_label = ttk.Label(center_frame, text="Annotated: 0/150", font=('Arial', 12, 'bold'))
        self.progress_label.pack(pady=5)
        
        # Canvas for image
        self.canvas = tk.Canvas(center_frame, bg='gray', cursor='cross')
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        # Bind mouse events
        self.canvas.bind('<ButtonPress-1>', self._on_left_press)
        self.canvas.bind('<B1-Motion>', self._on_left_drag)
        self.canvas.bind('<ButtonRelease-1>', self._on_left_release)
        self.canvas.bind('<ButtonPress-3>', self._on_right_click)
        
        # Right panel - Controls
        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=5)
        
        # Zoom buttons
        self.zoom_in_btn = ttk.Button(right_frame, text="Zoom +", command=self._start_zoom_in)
        self.zoom_in_btn.pack(pady=5, fill=tk.X)
        
        self.zoom_out_btn = ttk.Button(right_frame, text="Zoom -", command=self._zoom_out, state=tk.DISABLED)
        self.zoom_out_btn.pack(pady=5, fill=tk.X)
        
        # Spacer
        ttk.Frame(right_frame, height=20).pack()
        
        # OK button
        ok_btn = ttk.Button(right_frame, text="OK", command=self._on_ok, width=15)
        ok_btn.pack(pady=10, fill=tk.X)
        
        # Stop button
        stop_btn = ttk.Button(right_frame, text="STOP", command=self._on_stop, width=15)
        stop_btn.pack(pady=10, fill=tk.X)
        
        # Bbox count
        self.bbox_count_label = ttk.Label(right_frame, text="Bounding Boxes: 0")
        self.bbox_count_label.pack(pady=10)
    
    def _load_next_tile(self):
        """Load next random tile for annotation"""
        # Get annotated tile IDs
        annotated_ids = set(self.yolo_dataset.keys())
        
        # Get available tile IDs
        available_ids = [t['id'] for t in self.tiles_db if str(t['id']) not in annotated_ids]
        
        if not available_ids:
            tk.messagebox.showinfo("Complete", "All tiles have been annotated!")
            self._on_stop()
            return
        
        # Select random tile
        self.current_tile_id = random.choice(available_ids)
        
        # Load tile
        tile = next(t for t in self.tiles_db if t['id'] == self.current_tile_id)
        tile_geom = shape(tile['geometry'])
        
        # Crop map
        with rasterio.open(self.map_path) as src:
            out_image, out_transform = rasterio_mask(src, [tile_geom], crop=True)
            
            # Convert to RGB
            if out_image.shape[0] == 4:  # RGBA
                image_array = np.transpose(out_image[:3, :, :], (1, 2, 0))
            elif out_image.shape[0] == 3:  # RGB
                image_array = np.transpose(out_image, (1, 2, 0))
            else:  # Single band
                image_array = np.transpose(out_image[[0, 0, 0], :, :], (1, 2, 0))
            
            # Normalize to 0-255
            if image_array.max() > 255:
                image_array = ((image_array - image_array.min()) / (image_array.max() - image_array.min()) * 255).astype(np.uint8)
            else:
                image_array = image_array.astype(np.uint8)
        
        self.current_image = image_array
        self.tile_bounds = tile_geom.bounds
        self.bboxes = []
        self.is_zoomed = False
        
        # Update progress
        self.progress_label.config(text=f"Annotated: {len(self.yolo_dataset)}/150")
        
        # Display image
        self._display_image()
    
    def _display_image(self):
        """Display current image on canvas"""
        # Get canvas size
        self.canvas.update()
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
        
        if canvas_width <= 1 or canvas_height <= 1:
            # Canvas not ready yet, try again
            self.window.after(100, self._display_image)
            return
        
        # Get image to display
        if self.is_zoomed:
            display_image = self.zoomed_image
        else:
            display_image = self.current_image
        
        img_height, img_width = display_image.shape[:2]
        
        # Calculate scale to fit canvas
        scale_w = canvas_width / img_width
        scale_h = canvas_height / img_height
        scale = min(scale_w, scale_h, 1.0)  # Don't upscale
        
        new_width = int(img_width * scale)
        new_height = int(img_height * scale)
        
        # Create PIL image
        self.current_image_pil = Image.fromarray(display_image)
        resized_image = self.current_image_pil.resize((new_width, new_height), Image.Resampling.NEAREST)
        
        # Calculate display transform (canvas to image coordinates)
        offset_x = (canvas_width - new_width) // 2
        offset_y = (canvas_height - new_height) // 2
        
        # Transform: canvas -> image pixels
        self.display_transform = {
            'scale': 1.0 / scale,
            'offset_x': offset_x,
            'offset_y': offset_y
        }
        
        self.inverse_display_transform = {
            'scale': scale,
            'offset_x': offset_x,
            'offset_y': offset_y
        }
        
        # Draw bboxes on image
        draw_image = resized_image.copy()
        draw = ImageDraw.Draw(draw_image)
        
        for bbox in self.bboxes:
            # Transform bbox to display coordinates
            x1, y1, x2, y2 = self._bbox_to_display(bbox)
            draw.rectangle([x1, y1, x2, y2], outline='red', width=2)
        
        # Convert to PhotoImage
        self.photo_image = ImageTk.PhotoImage(draw_image)
        
        # Clear canvas and display
        self.canvas.delete('all')
        self.canvas.create_image(offset_x, offset_y, anchor=tk.NW, image=self.photo_image)
        
        # Update bbox count
        self.bbox_count_label.config(text=f"Bounding Boxes: {len(self.bboxes)}")
    
    def _canvas_to_image(self, canvas_x, canvas_y):
        """Convert canvas coordinates to image coordinates"""
        img_x = (canvas_x - self.display_transform['offset_x']) * self.display_transform['scale']
        img_y = (canvas_y - self.display_transform['offset_y']) * self.display_transform['scale']
        return img_x, img_y
    
    def _image_to_canvas(self, img_x, img_y):
        """Convert image coordinates to canvas coordinates"""
        canvas_x = img_x * self.inverse_display_transform['scale'] + self.inverse_display_transform['offset_x']
        canvas_y = img_y * self.inverse_display_transform['scale'] + self.inverse_display_transform['offset_y']
        return canvas_x, canvas_y
    
    def _bbox_to_display(self, bbox):
        """Convert bbox from image coordinates to display coordinates"""
        x1, y1, x2, y2 = bbox
        dx1, dy1 = self._image_to_canvas(x1, y1)
        dx2, dy2 = self._image_to_canvas(x2, y2)
        return dx1, dy1, dx2, dy2
    
    def _on_left_press(self, event):
        """Handle left mouse button press"""
        if self.zoom_mode:
            self.zoom_start_x = event.x
            self.zoom_start_y = event.y
            self.is_drawing = True
        else:
            self.start_x = event.x
            self.start_y = event.y
            self.is_drawing = True
    
    def _on_left_drag(self, event):
        """Handle left mouse button drag"""
        if self.is_drawing:
            # Remove previous rectangle
            if self.current_rect:
                self.canvas.delete(self.current_rect)
            
            # Draw new rectangle
            self.current_rect = self.canvas.create_rectangle(
                self.start_x if not self.zoom_mode else self.zoom_start_x,
                self.start_y if not self.zoom_mode else self.zoom_start_y,
                event.x, event.y,
                outline='yellow' if self.zoom_mode else 'red',
                width=2
            )
    
    def _on_left_release(self, event):
        """Handle left mouse button release"""
        if self.is_drawing:
            if self.zoom_mode:
                # Execute zoom
                self._execute_zoom(self.zoom_start_x, self.zoom_start_y, event.x, event.y)
                self.zoom_mode = False
                if self.current_rect:
                    self.canvas.delete(self.current_rect)
                    self.current_rect = None
            else:
                # Add bbox
                if self.current_rect:
                    self.canvas.delete(self.current_rect)
                    self.current_rect = None
                
                # Convert to image coordinates
                img_x1, img_y1 = self._canvas_to_image(self.start_x, self.start_y)
                img_x2, img_y2 = self._canvas_to_image(event.x, event.y)
                
                # Ensure proper order
                x1, x2 = min(img_x1, img_x2), max(img_x1, img_x2)
                y1, y2 = min(img_y1, img_y2), max(img_y1, img_y2)
                
                # Add bbox if valid size
                if abs(x2 - x1) > 5 and abs(y2 - y1) > 5:
                    self.bboxes.append([x1, y1, x2, y2])
                    self._display_image()
            
            self.is_drawing = False
    
    def _on_right_click(self, event):
        """Handle right mouse button click (delete bbox)"""
        # Convert to image coordinates
        img_x, img_y = self._canvas_to_image(event.x, event.y)
        
        # Find bbox containing point
        for i, bbox in enumerate(self.bboxes):
            x1, y1, x2, y2 = bbox
            if x1 <= img_x <= x2 and y1 <= img_y <= y2:
                self.bboxes.pop(i)
                self._display_image()
                break
    
    def _start_zoom_in(self):
        """Start zoom mode"""
        self.zoom_mode = True
        self.canvas.config(cursor='tcross')
        self.zoom_in_btn.config(state=tk.DISABLED)
    
    def _execute_zoom(self, x1, y1, x2, y2):
        """Execute zoom to selected region"""
        # Convert to image coordinates
        img_x1, img_y1 = self._canvas_to_image(x1, y1)
        img_x2, img_y2 = self._canvas_to_image(x2, y2)
        
        # Ensure proper order
        x1, x2 = int(min(img_x1, img_x2)), int(max(img_x1, img_x2))
        y1, y2 = int(min(img_y1, img_y2)), int(max(img_y1, img_y2))
        
        # Get current image
        current = self.zoomed_image if self.is_zoomed else self.current_image
        
        # Crop to zoom region
        h, w = current.shape[:2]
        x1 = max(0, x1)
        y1 = max(0, y1)
        x2 = min(w, x2)
        y2 = min(h, y2)
        
        if x2 - x1 < 10 or y2 - y1 < 10:
            return  # Too small
        
        self.zoomed_image = current[y1:y2, x1:x2]
        
        # Update zoom transform
        if self.is_zoomed:
            # Compound transforms
            old_transform = self.zoom_transform
            self.zoom_transform = {
                'x1': old_transform['x1'] + x1,
                'y1': old_transform['y1'] + y1,
                'x2': old_transform['x1'] + x2,
                'y2': old_transform['y1'] + y2
            }
        else:
            self.zoom_transform = {'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2}
        
        self.is_zoomed = True
        self.zoom_in_btn.config(state=tk.DISABLED)
        self.zoom_out_btn.config(state=tk.NORMAL)
        self.canvas.config(cursor='cross')
        
        self._display_image()
    
    def _zoom_out(self):
        """Zoom out to original image"""
        self.is_zoomed = False
        self.zoomed_image = None
        self.zoom_transform = None
        self.zoom_in_btn.config(state=tk.NORMAL)
        self.zoom_out_btn.config(state=tk.DISABLED)
        self._display_image()
    
    def _on_ok(self):
        """Save current annotations and load next tile"""
        # Convert bboxes to YOLO format (normalized coordinates)
        if self.is_zoomed:
            # Convert bboxes from zoomed coordinates to original
            img_h, img_w = self.current_image.shape[:2]
            zt = self.zoom_transform
            
            yolo_bboxes = []
            for bbox in self.bboxes:
                x1, y1, x2, y2 = bbox
                # Convert to original image coordinates
                orig_x1 = zt['x1'] + x1
                orig_y1 = zt['y1'] + y1
                orig_x2 = zt['x1'] + x2
                orig_y2 = zt['y1'] + y2
                
                # Convert to YOLO format (normalized)
                x_center = ((orig_x1 + orig_x2) / 2) / img_w
                y_center = ((orig_y1 + orig_y2) / 2) / img_h
                width = (orig_x2 - orig_x1) / img_w
                height = (orig_y2 - orig_y1) / img_h
                
                yolo_bboxes.append([x_center, y_center, width, height])
        else:
            img_h, img_w = self.current_image.shape[:2]
            yolo_bboxes = []
            for bbox in self.bboxes:
                x1, y1, x2, y2 = bbox
                x_center = ((x1 + x2) / 2) / img_w
                y_center = ((y1 + y2) / 2) / img_h
                width = (x2 - x1) / img_w
                height = (y2 - y1) / img_h
                yolo_bboxes.append([x_center, y_center, width, height])
        
        # Save to dataset
        self.yolo_dataset[str(self.current_tile_id)] = {
            'tile_id': self.current_tile_id,
            'bboxes': yolo_bboxes
        }
        
        # Load next tile
        self._load_next_tile()
    
    def _on_stop(self):
        """Stop annotation and close window"""
        # Save final annotations
        if len(self.bboxes) > 0:
            self._on_ok()
        
        # Close window
        self.window.destroy()
        
        # Callback to main GUI
        self.callback(self.yolo_dataset)
    
    # Initialize zoom mode flag
    zoom_mode = False
