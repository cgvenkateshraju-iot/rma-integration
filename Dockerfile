FROM python:3.10

# Set environment variables
# Use a fuller Debian-based image instead of slim
FROM python:3.10

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set working directory
WORKDIR /app

# Install system dependencies including lsusb
RUN apt-get update && \
    apt-get install -y usbutils && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*
    

# Copy only requirements.txt first to leverage Docker caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# Copy the rest of the application code
COPY . .

# Expose the app port
EXPOSE 8043

# Cleanup + run FastAPI
# Use a fuller Debian-based image instead of slim
FROM python:3.10

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set working directory
WORKDIR /app

# Install system dependencies including lsusb
RUN apt-get update && \
    apt-get install -y usbutils && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*
    

# Copy only requirements.txt first to leverage Docker caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# Copy the rest of the application code
COPY . .

# Expose the app port
EXPOSE 8043

# Run the FastAPI server
CMD ["python", "log_server.py"]
