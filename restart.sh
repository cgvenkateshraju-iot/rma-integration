#!/bin/bash
docker stop log_server_app_mini 2>/dev/null
docker rm log_server_app_mini 2>/dev/null
docker buildx build -t rma_api .
docker run -d --name log_server_app_mini -p 8043:8043 \
  -v /home/rma-admin/Project/RMA-TEST-REPORT-AUTOMATION:/app \
  -v /home/rma-admin/Project/RMA-TEST-REPORT-AUTOMATION/Target:/app/Target \
  -e RUNNING_IN_DOCKER=1 rma_api
echo "✅ Container started successfully!"
echo "📋 Showing logs (press Ctrl+C to exit)..."
echo "----------------------------------------"
docker logs -f log_server_app_mini
