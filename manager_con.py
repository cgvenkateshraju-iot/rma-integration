import paramiko
import os
import zipfile

host = "192.168.0.10"
port = 22
username = "pi"
password = "raspberry"

remote_folder = "/home/pi/router_logs/632410033022"
remote_zip = "/home/pi/router_logs/632410033022.zip"

local_target_folder = "/home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION/Target"
local_zip = os.path.join(local_target_folder, "632410033022.zip")
local_extract_path = os.path.join(local_target_folder, "632410033022")

os.makedirs(local_target_folder, exist_ok=True)

# ----------------------------
# 1️⃣ Connect to Raspberry Pi
# ----------------------------
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(hostname=host, port=port, username=username, password=password)
sftp = client.open_sftp()

# ----------------------------
# 2️⃣ ZIP the folder on the Pi
# ----------------------------
zip_cmd = f"cd /home/pi/router_logs && zip -r 632410033022.zip 632410033022"
stdin, stdout, stderr = client.exec_command(zip_cmd)

# Wait for ZIP creation
stdout.channel.recv_exit_status()

print("✔ Folder zipped on Raspberry Pi.")

# ----------------------------
# 3️⃣ Download the ZIP to local
# ----------------------------
sftp.get(remote_zip, local_zip)
print("✔ ZIP downloaded to local:", local_zip)

# ----------------------------
# 4️⃣ Unzip locally into Target folder
# ----------------------------
os.makedirs(local_extract_path, exist_ok=True)

with zipfile.ZipFile(local_zip, 'r') as zip_ref:
    zip_ref.extractall(local_extract_path)

print("✔ ZIP extracted to:", local_extract_path)

# ----------------------------
# 5️⃣ Close connections
# ----------------------------
sftp.close()
client.close()

print("🎉 Folder transfer complete!")
