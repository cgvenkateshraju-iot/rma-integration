#!/bin/bash
# TARGET_FILE="/home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION/target_pi.txt"
SCRIPT_DIR="$(dirname "$(readlink -f "$0")")"
TARGET_FILE="$SCRIPT_DIR/target_pi.txt"
echo "SCRIPT_DIR = $SCRIPT_DIR"
echo "TARGET_FILE = $TARGET_FILE"

CHECK_TIMEOUT=15 # Timeout for each SSH check in seconds
MAX_WAIT=300     # Maximum wait time: 3 minutes (180 seconds)

# Use environment variable if set by Python, otherwise use script directory
RESULT_FILE="${USB_OUTPUT_FILE:-$SCRIPT_DIR/usb_check_result.json}"
echo "RESULT_FILE = $RESULT_FILE"

START_TIME=$(date +%s)

# Function to check single Pi
check_pi() {
    local ip=$1
    local result=$(timeout $CHECK_TIMEOUT sshpass -p "raspberry" ssh -o StrictHostKeyChecking=no -o ConnectTimeout=$CHECK_TIMEOUT pi@$ip \
        "test -n \"\$(find /home/pi/router_logs/ -name '.USB_connected*' -print -quit 2>/dev/null)\" && echo 'true' || echo 'false'" 2>/dev/null)
    
    if [ -z "$result" ]; then
        result="unreachable"
    fi
    
    echo "$ip:$result"
}

export -f check_pi
export CHECK_TIMEOUT

# Read all IPs into array
declare -A PI_MAP
while IFS=: read -r ip key; do
    PI_MAP["$ip"]="$key"
done < "$TARGET_FILE"

IPS=("${!PI_MAP[@]}")

echo "Starting USB connection check (max wait: ${MAX_WAIT}s)..."

# Keep checking until all reachable Pis have USB file OR timeout
while true; do
    CURRENT_TIME=$(date +%s)
    ELAPSED=$((CURRENT_TIME - START_TIME))
    
    # Check if we've exceeded max wait time
    if [ $ELAPSED -ge $MAX_WAIT ]; then
        echo "TIMEOUT: Reached maximum wait time of ${MAX_WAIT}s" >&2
        break
    fi
    
    # Run parallel checks
    results=$(printf "%s\n" "${IPS[@]}" | parallel -j 10 check_pi)
    
    # Parse results
    reachable_count=0
    true_count=0
    false_count=0
    
    # Build JSON
    echo "{" > "$RESULT_FILE"
    first=true
    
    while IFS=: read -r ip status; do
        if [ "$first" = true ]; then
            first=false
        else
            echo "," >> "$RESULT_FILE"
        fi
        
        echo -n "  \"$ip\": \"$status\"" >> "$RESULT_FILE"
        
        if [ "$status" != "unreachable" ]; then
            ((reachable_count++))
            if [ "$status" = "true" ]; then
                ((true_count++))
            else
                ((false_count++))
            fi
        fi
    done <<< "$results"
    
    echo "" >> "$RESULT_FILE"
    echo "}" >> "$RESULT_FILE"
    
    # Check if all reachable Pis have USB file
    if [ $reachable_count -gt 0 ] && [ $false_count -eq 0 ]; then
        echo "SUCCESS: All $true_count reachable Pi(s) have USB connected file (took ${ELAPSED}s)" >&2
        cat "$RESULT_FILE"
        exit 0
    fi
    
    echo "Check #$((ELAPSED / 3)): $true_count true, $false_count false, $((${#IPS[@]} - reachable_count)) unreachable (elapsed: ${ELAPSED}s)"
    
    # Wait 1 second before next check
    sleep 1
done

# Timeout reached
cat "$RESULT_FILE"

if [ $reachable_count -eq 0 ]; then
    echo "ERROR: No Pis are reachable after ${MAX_WAIT}s" >&2
    exit 2
else
    echo "FAILURE: After ${MAX_WAIT}s, $false_count reachable Pi(s) still missing USB connected file" >&2
    exit 1
fi