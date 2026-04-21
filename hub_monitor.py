import subprocess
import time

def get_connected_devices():
    result = subprocess.run(['lsusb', '-t'], stdout=subprocess.PIPE, text=True)
    return result.stdout

print("🔍 Watching USB hubs on Port 1 of Bus 001 and Bus 002...")
previous = get_connected_devices()

while True:
    current = get_connected_devices()
    if current != previous:
        print("\n🔄 USB Change Detected:")
        print(current)
        previous = current
    time.sleep(1)

