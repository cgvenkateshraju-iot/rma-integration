# # # #!/bin/bash

# # # cat /home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION/target_pi.txt | \
# # # parallel -j 10 --timeout 30 '
# # #   ip=$(echo {} | cut -d":" -f1)
# # #   sshpass -p "raspberry" rsync -avz --progress --timeout=20 \
# # #     -e "ssh -o StrictHostKeyChecking=no" \
# # #     --include="*/" \
# # #     --include="*/*" \
# # #     --exclude="*" \
# # #     pi@$ip:/home/pi/router_logs/ \
# # #     /home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION/Target/$ip/
# # # '


# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Define paths relative to script directory
TARGET_FILE="$SCRIPT_DIR/target_pi.txt"
TARGET_DIR="$SCRIPT_DIR/Target"

# Create Target directory if it doesn't exist
mkdir -p "$TARGET_DIR"

# Run parallel rsync
cat "$TARGET_FILE" | \
parallel -j 10 --timeout 30 '
  ip=$(echo {} | cut -d":" -f1)
  mkdir -p "'"$TARGET_DIR"'/$ip"
  sshpass -p "raspberry" rsync -avz --progress --timeout=20 \
    -e "ssh -o StrictHostKeyChecking=no" \
    --include="*/" \
    --include="*/*" \
    --exclude="*" \
    pi@$ip:/home/pi/router_logs/ \
    "'"$TARGET_DIR"'/$ip/"
'
# #!/bin/bash

# # Get the directory where this script is located
# SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# # Define paths relative to script directory
# TARGET_FILE="$SCRIPT_DIR/target_pi.txt"
# TARGET_DIR="$SCRIPT_DIR/Target"

# # Create Target directory if it doesn't exist
# mkdir -p "$TARGET_DIR"

# # Run parallel rsync
# cat "$TARGET_FILE" | \
# parallel -j 10 --timeout 30 '
#   ip=$(echo {} | cut -d":" -f1)
#   mkdir -p "'"$TARGET_DIR"'/$ip"
  
#   folder_count=$(sshpass -p "raspberry" ssh -o StrictHostKeyChecking=no pi@$ip "ls -1 /home/pi/router_logs/ 2>/dev/null | wc -l")
  
#   if [ "$folder_count" -gt 1 ]; then
#     first_folder=$(sshpass -p "raspberry" ssh -o StrictHostKeyChecking=no pi@$ip "ls /home/pi/router_logs/ | head -1")
#     sshpass -p "raspberry" rsync -avz --progress --timeout=20 \
#       -e "ssh -o StrictHostKeyChecking=no" \
#       pi@$ip:/home/pi/router_logs/$first_folder/ \
#       "'"$TARGET_DIR"'/$ip/$first_folder/"
#   else
#     sshpass -p "raspberry" rsync -avz --progress --timeout=20 \
#       -e "ssh -o StrictHostKeyChecking=no" \
#       --include="*/" \
#       --include="*/*" \
#       --exclude="*" \
#       pi@$ip:/home/pi/router_logs/ \
#       "'"$TARGET_DIR"'/$ip/"
#   fi
# '
