#!/bin/bash

TARGET_FILE="/home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION/target_pi.txt"
CHECK_TIMEOUT=15 # Timeout for each SSH operation in seconds
ROUTER_LOGS_DIR="/home/pi/router_logs"

# Function to clear router_logs on a single Pi
clear_pi_logs() {
    local ip=$1
    local label=$2
    
    # Attempt to clear all contents in router_logs directory
    result=$(timeout $CHECK_TIMEOUT sshpass -p "raspberry" ssh -o StrictHostKeyChecking=no -o ConnectTimeout=$CHECK_TIMEOUT pi@$ip \
        "sudo rm -rf ${ROUTER_LOGS_DIR}/* ${ROUTER_LOGS_DIR}/.[!.]* ${ROUTER_LOGS_DIR}/..?* 2>/dev/null && echo 'success' || echo 'failed'" 2>/dev/null)
    
    if [ "$result" = "success" ]; then
        echo "$ip:$label:success"
        return 0
    elif [ -z "$result" ]; then
        echo "$ip:$label:unreachable"
        return 2
    else
        echo "$ip:$label:failed"
        return 1
    fi
}

export -f clear_pi_logs
export CHECK_TIMEOUT
export ROUTER_LOGS_DIR

# Check if target file exists
if [ ! -f "$TARGET_FILE" ]; then
    echo "ERROR: Target file not found: $TARGET_FILE" >&2
    exit 1
fi

# Read all IPs and labels
declare -a PI_ENTRIES

while IFS=: read -r ip label; do
    PI_ENTRIES+=("$ip:$label")
done < "$TARGET_FILE"

total_count=${#PI_ENTRIES[@]}

if [ $total_count -eq 0 ]; then
    echo "ERROR: No Pis found in target file" >&2
    exit 1
fi

echo "=========================================="
echo "Router Logs Cleanup Script"
echo "=========================================="
echo "Found $total_count Pi(s) to clean"
echo "Starting parallel cleanup..."
echo ""

# Clear logs on all Pis in parallel using GNU parallel
results=$(printf "%s\n" "${PI_ENTRIES[@]}" | parallel -j 20 --colsep ':' clear_pi_logs {1} {2})

# Parse results
success_count=0
failed_count=0
unreachable_count=0

echo "Results:"
echo "----------------------------------------"

while IFS=: read -r ip label status; do
    if [ "$status" = "success" ]; then
        echo "✓ $label ($ip) - Successfully cleared"
        ((success_count++))
    elif [ "$status" = "unreachable" ]; then
        echo "✗ $label ($ip) - Unreachable"
        ((unreachable_count++))
    else
        echo "✗ $label ($ip) - Failed to clear"
        ((failed_count++))
    fi
done <<< "$results"

echo ""
echo "=========================================="
echo "Cleanup Summary"
echo "=========================================="
echo "Total Pis:            $total_count"
echo "Successfully cleared: $success_count"
echo "Failed to clear:      $failed_count"
echo "Unreachable:          $unreachable_count"
echo "=========================================="

# Exit with appropriate code
if [ $success_count -eq $total_count ]; then
    echo "✓ All Pi router logs cleared successfully!"
    exit 0
elif [ $unreachable_count -eq $total_count ]; then
    echo "✗ All Pis were unreachable!"
    exit 2
else
    echo "⚠ Some Pis could not be cleared"
    exit 1
fi