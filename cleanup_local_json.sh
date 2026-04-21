#!/bin/bash
echo "🧹 [Cleanup] Deleting contents of /app/local_json..."

# Ensure the folder exists
mkdir -p /app/local_json

# Remove all contents inside, but not the folder itself
find /app/local_json -mindepth 1 -exec rm -rf {} + 2>/dev/null

echo "✅ [Cleanup] Done cleaning /app/local_json"
