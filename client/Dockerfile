FROM python:3.10-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    python3-tk \
    gdal-bin \
    libgdal-dev \
    libpq-dev \
    x11-apps \
    && rm -rf /var/lib/apt/lists/*

# Set environment variables
ENV GDAL_CONFIG=/usr/bin/gdal-config
ENV CPLUS_INCLUDE_PATH=/usr/include/gdal
ENV C_INCLUDE_PATH=/usr/include/gdal
ENV DISPLAY=:0

# Set working directory
WORKDIR /app

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY main.py .
COPY annotation_gui.py .

# Create data directory
RUN mkdir -p /app/data/maps /app/data/datasets /app/data/tiles

# Run the application
CMD ["python", "main.py"]
