# ============================================================
# Dockerfile for MP3 to MIDI Transcriber
# Deploy to Google Cloud Run
# ============================================================

# Use Python slim image to keep size manageable
FROM python:3.11-slim

# Install system dependencies for audio processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements first (for Docker cache)
COPY requirements.txt .

# Install Python dependencies
# Use CPU-only PyTorch to reduce image size (~800MB vs ~3GB)
RUN pip install --no-cache-dir \
    torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY server.py .
COPY index.html .
COPY style.css .

# Cloud Run uses PORT environment variable
ENV PORT=8080

# Expose port
EXPOSE 8080

# Run with gunicorn for production
RUN pip install --no-cache-dir gunicorn

# Start server
# Cloud Run sets $PORT, gunicorn binds to it
# Timeout 300s for long transcription processes
CMD exec gunicorn --bind :$PORT --workers 1 --threads 4 --timeout 300 server:app
