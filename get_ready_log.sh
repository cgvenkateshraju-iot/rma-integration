#!/bin/bash

SCRIPT_DIR="$(dirname "$(readlink -f "$0")")"
TARGET_FILE="$SCRIPT_DIR/target_pi.txt"
# echo "SCRIPT_DIR = $SCRIPT_DIR"
# echo "TARGET_FILE = $TARGET_FILE"

CHECK_TIMEOUT=15 # Timeout for each SSH check in seconds

# Use environment variable if set by Python, otherwise use script directory
RESULT_FILE="${READY_LOGGING_OUTPUT_FILE:-$SCRIPT_DIR/ready_logging_check_result.json}"
# echo "RESULT_FILE = $RESULT_FILE"

# Function to check single Pi for .get_ready_logging_* file
check_pi() {
    local ip=$1
    
    # Check for any file starting with .get_ready_logging_
    local result=$(timeout $CHECK_TIMEOUT sshpass -p "raspberry" ssh -o StrictHostKeyChecking=no -o ConnectTimeout=$CHECK_TIMEOUT pi@$ip \
        "test -n \"\$(find /home/pi/router_logs/ -name '.get_ready_logging_*' -print -quit 2>/dev/null)\" && echo 'true' || echo 'false'" 2>/dev/null)
    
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

echo "Checking for .get_ready_logging_* files on all Pis..." >&2

# Run parallel checks ONCE and return immediately
results=$(printf "%s\n" "${IPS[@]}" | parallel -j 10 check_pi)

# Parse results
reachable_count=0
true_count=0
false_count=0
unreachable_count=0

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
    
    if [ "$status" = "unreachable" ]; then
        ((unreachable_count++))
    elif [ "$status" = "true" ]; then
        ((true_count++))
        ((reachable_count++))
    else
        ((false_count++))
        ((reachable_count++))
    fi
done <<< "$results"

echo "" >> "$RESULT_FILE"
echo "}" >> "$RESULT_FILE"

# Log summary
echo "Check complete: $true_count ready for logging, $false_count not ready, $unreachable_count unreachable" >&2

# Output the result file
cat "$RESULT_FILE"

# Exit with appropriate code
if [ $reachable_count -eq 0 ]; then
    echo "WARNING: No Pis are reachable" >&2
    exit 2
elif [ $false_count -eq 0 ]; then
    echo "SUCCESS: All $reachable_count reachable Pi(s) have .get_ready_logging_* file" >&2
    exit 0
else
    echo "PARTIAL: $true_count ready for logging, $false_count not ready" >&2
    exit 1
fi