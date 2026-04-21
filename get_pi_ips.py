# #!/usr/bin/env python3
# """
# Quick script to find IP addresses for all Pis in pis.json
# and save them to target_pi.txt
# """
# import json
# import subprocess
# import re
# from pathlib import Path

# # Configuration
# PIS_JSON = Path("hot_transfer/pis.json")
# OUTPUT_FILE = Path("/home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION/target_pi.txt")
# SCAN_TIMEOUT = 10

# def run_command(cmd):
#     """Run a shell command and return output"""
#     try:
#         result = subprocess.run(
#             cmd,
#             shell=True,
#             capture_output=True,
#             text=True,
#             timeout=SCAN_TIMEOUT
#         )
#         return result.stdout
#     except Exception as e:
#         print(f"Error running command: {e}")
#         return ""

# def get_arp_mappings():
#     """
#     Scan network and build MAC -> IP mapping
#     Uses multiple methods for reliability
#     """
#     mac_to_ip = {}
    
#     # Method 1: arp-scan (best)
#     print("🔍 Scanning network with arp-scan...")
#     for iface in ["enp170s0", "wlo1", "eth0", "wlan0"]:
#         output = run_command(f"sudo arp-scan --interface {iface} --localnet 2>/dev/null")
#         mac_to_ip.update(parse_arp_scan(output))
    
#     # Method 2: ip neigh (kernel ARP cache)
#     print("🔍 Checking kernel ARP cache...")
#     output = run_command("ip neigh show")
#     mac_to_ip.update(parse_ip_neigh(output))
    
#     # Method 3: arp -n (legacy)
#     output = run_command("arp -n")
#     mac_to_ip.update(parse_arp_n(output))
    
#     return mac_to_ip

# def parse_arp_scan(output):
#     """Parse arp-scan output"""
#     mappings = {}
#     for line in output.splitlines():
#         parts = line.split()
#         if len(parts) >= 2 and re.match(r"^\d{1,3}(\.\d{1,3}){3}$", parts[0]):
#             ip = parts[0]
#             mac = parts[1].lower()
#             if re.match(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$", mac):
#                 mappings[mac] = ip
#     return mappings

# def parse_ip_neigh(output):
#     """Parse 'ip neigh show' output"""
#     mappings = {}
#     for line in output.splitlines():
#         # Format: 192.168.0.4 dev enp170s0 lladdr b8:27:eb:4a:4b:ea REACHABLE
#         parts = line.split()
#         if "lladdr" in parts:
#             try:
#                 ip_idx = 0
#                 mac_idx = parts.index("lladdr") + 1
#                 ip = parts[ip_idx]
#                 mac = parts[mac_idx].lower()
#                 if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", ip) and \
#                    re.match(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$", mac):
#                     mappings[mac] = ip
#             except (ValueError, IndexError):
#                 pass
#     return mappings

# def parse_arp_n(output):
#     """Parse 'arp -n' output"""
#     mappings = {}
#     for line in output.splitlines():
#         parts = line.split()
#         if len(parts) >= 3 and re.match(r"^\d{1,3}(\.\d{1,3}){3}$", parts[0]):
#             ip = parts[0]
#             mac = parts[2].lower()
#             if re.match(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$", mac):
#                 mappings[mac] = ip
#     return mappings

# def main():
#     # Load Pis from JSON
#     if not PIS_JSON.exists():
#         print(f"Error: {PIS_JSON} not found!")
#         return
    
#     with open(PIS_JSON) as f:
#         pis = json.load(f)
    
#     print(f"Loaded {len(pis)} Pis from {PIS_JSON}\n")
    
#     # Get network mappings
#     mac_to_ip = get_arp_mappings()
    
#     print(f"\n Found {len(mac_to_ip)} devices on network\n")
#     print("="*70)
#     print(f"{'Name':<25} {'MAC Address':<20} {'IP Address':<15}")
#     print("="*70)
    
#     found_count = 0
#     found_ips = []  # Collect IPs for output file
    
#     for mac, name in pis.items():
#         mac_lower = mac.lower()
#         ip = mac_to_ip.get(mac_lower, "NOT FOUND")
#         status = "yes" if ip != "NOT FOUND" else "no"
#         print(f"{status} {name:<23} {mac:<20} {ip:<15}")
#         if ip != "NOT FOUND":
#             found_count += 1
#             found_ips.append(ip)
    
#     print("="*70)
#     print(f"\nSummary: {found_count}/{len(pis)} Pis found on network")
    
#     # Write IPs to target_pi.txt
#     if found_ips:
#         OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
#         with open(OUTPUT_FILE, 'w') as f:
#             for ip in found_ips:
#                 f.write(f"{ip}\n")
#         print(f"\nSaved {len(found_ips)} IP addresses to: {OUTPUT_FILE}")
#         print(f"   IPs saved: {', '.join(found_ips)}")
#     else:
#         print(f"\nNo IPs found - {OUTPUT_FILE} not created")
    
#     if found_count < len(pis):
#         print("\n Tips for missing Pis:")
#         print("   • Ensure they're powered on and connected to the network")
#         print("   • Check if they're on the same subnet")
#         print("   • Wait 30 seconds and run this script again")
#         print("   • Try: sudo arp-scan --localnet")

# if __name__ == "__main__":
#     main()

# @app.get("/pi/reachable")
# def pi_reachable_api():
#     import json, subprocess, re, os
#     from pathlib import Path

#     PIS_JSON = Path("hot_transfer/pis.json")
#     TARGET_FILE = Path("/home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION/target_pi.txt")
#     SCAN_TIMEOUT = 10

#     def run(cmd):
#         try:
#             out = subprocess.run(cmd, shell=True, text=True,
#                                  capture_output=True, timeout=SCAN_TIMEOUT)
#             return out.stdout
#         except:
#             return ""

#     def parse(output):
#         mac_to_ip = {}
#         for line in output.splitlines():
#             parts = line.split()
#             if len(parts) < 2:
#                 continue

#             # find IP
#             ip = next((p for p in parts
#                        if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", p)), None)

#             # find MAC
#             mac = next((p.lower() for p in parts
#                         if re.match(r"^[0-9a-f]{2}(:[0-9a-f]{2}){5}$", p.lower())), None)

#             if ip and mac:
#                 mac_to_ip[mac] = ip
#         return mac_to_ip

#     # Load JSON
#     if not PIS_JSON.exists():
#         return {"error": "pis.json missing"}

#     pis = json.loads(PIS_JSON.read_text())

#     # scan network
#     mac_to_ip = {}
#     for iface in ["enp170s0", "wlo1", "eth0", "wlan0"]:
#         mac_to_ip.update(parse(run(f"sudo arp-scan --interface {iface} --localnet 2>/dev/null")))
#     mac_to_ip.update(parse(run("ip neigh show")))
#     mac_to_ip.update(parse(run("arp -n")))
#     print("ARP Reachable Devices (MAC → IP):")
#     print(mac_to_ip)

#     # return dictionary (label → boolean)
#     result = {}

#     # new dict for text file (ip → label)
#     ip_to_label = {}

#     # build data
#     for mac, label in pis.items():
#         is_active = mac.lower() in mac_to_ip
#         result[label] = is_active

#         if is_active:
#             ip = mac_to_ip[mac.lower()]
#             ip_to_label[ip] = label

#     # write ip_to_label → text file
#     TARGET_FILE.parent.mkdir(parents=True, exist_ok=True)

#     with open(TARGET_FILE, "w") as f:
#         for ip, label in ip_to_label.items():
#             f.write(f"{ip}:{label}\n")

#     # return SAME RESPONSE as before
#     return result

# res = pi_reachable_api()
# print(res)



# def check_usb_status():
#     """
#     Runs the check_usb_connected.sh script, extracts JSON output,
#     maps IPs to RMA keys using target_pi.txt, 
#     and returns it as a Python dictionary.
#     """
#     import subprocess
#     import json
#     import re
#     import os
    
#     # Use absolute paths
#     BASE_DIR = "/home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION"
#     TARGET_FILE = os.path.join(BASE_DIR, "target_pi.txt")
#     SCRIPT_PATH = os.path.join(BASE_DIR, "check_usb_connected.sh")
    
#     # --- Load mapping (IP → RMA key) ---
#     ip_to_key = {}
#     try:
#         with open(TARGET_FILE, "r") as f:
#             for line in f:
#                 line = line.strip()
#                 if ":" in line:
#                     ip, key = line.split(":", 1)
#                     ip_to_key[ip.strip()] = key.strip()
        
#         print(f"[USB Check] Loaded ip_to_key mapping: {ip_to_key}")
                    
#     except Exception as e:
#         return {"success": False, "error": f"Failed to read target file: {e}"}
    
#     try:
#         # Run shell script with absolute path and explicit working directory
#         result = subprocess.run(
#             ["bash", SCRIPT_PATH],
#             capture_output=True,
#             text=True,
#             timeout=200,
#             cwd=BASE_DIR
#         )
        
#         stdout = result.stdout.strip()
#         stderr = result.stderr.strip()
        
#         print("[USB Check] Raw STDOUT:", repr(stdout))
        
#         # Extract JSON from output
#         match = re.search(r'\{[\s\S]*\}', stdout)
#         if not match:
#             raise ValueError(f"No JSON found in script output.\nOutput was:\n{stdout}")
        
#         json_text = match.group(0).strip()
#         print(f"[USB Check] Extracted JSON text: {repr(json_text)}")
        
#         data = json.loads(json_text)
#         print(f"[USB Check] Parsed data BEFORE mapping: {data}")
#         print(f"[USB Check] Data keys type and values: {[(repr(k), type(k)) for k in data.keys()]}")
        
#         # --- MAP IP KEYS TO RMA KEYS ---
#         mapped = {}
#         for ip, status in data.items():
#             print(f"[USB Check] Processing IP: {repr(ip)} (type: {type(ip)})")
#             print(f"[USB Check] Looking for {repr(ip)} in mapping...")
#             print(f"[USB Check] Mapping keys: {list(ip_to_key.keys())}")
            
#             mapped_key = ip_to_key.get(ip, ip)  # fallback to IP if key missing
#             print(f"[USB Check] Result: {repr(ip)} -> {repr(mapped_key)}")
#             mapped[mapped_key] = status
        
#         print(f"[USB Check] Final mapped result: {mapped}")
#         return {"success": True, "data": mapped}
        
#     except subprocess.TimeoutExpired:
#         return {"success": False, "error": "USB check script timed out"}
#     except json.JSONDecodeError as e:
#         return {"success": False, "error": f"Invalid JSON: {e}"}
#     except Exception as e:
#         return {"success": False, "error": str(e)}

# res = check_usb_status()
# print(res)


# import re
# from pathlib import Path

# def memory_summary(ip_address: str):
#     """
#     Extract memory summary from sysstatus.txt file
#     """
#     try:
#         # Base path for target logs
#         base_path = Path("/home/cvgai/Desktop/Project/RMA-TEST-REPORT-AUTOMATION/Target")
        
#         # Construct the IP address folder path
#         ip_folder = base_path / ip_address
        
#         # Check if IP folder exists
#         if not ip_folder.exists():
#             return {"error": f"IP address folder not found: {ip_address}"}
        
#         # Find all subdirectories (zip_id folders) in the IP folder
#         zip_folders = [d for d in ip_folder.iterdir() if d.is_dir()]
        
#         if not zip_folders:
#             return {"error": f"No zip_id folders found for IP: {ip_address}"}
        
#         # Get the most recent zip_id folder
#         zip_folders.sort(key=lambda x: x.name, reverse=True)
#         zip_id_folder = zip_folders[0]
#         zip_id = zip_id_folder.name
        
#         print(f"Found zip_id: {zip_id}")
#         print(f"Looking for file: {zip_id_folder / 'sysstatus.txt'}")
        
#         # Path to sysstatus.txt
#         sysstatus_file = zip_id_folder / "sysstatus.txt"
        
#         if not sysstatus_file.exists():
#             return {"error": f"sysstatus.txt not found in {zip_id_folder}"}
        
#         # Read and parse the file
#         with open(sysstatus_file, 'r') as f:
#             content = f.read()
        
#         print(f"File size: {len(content)} bytes")
        
#         # Find the memory section
#         pattern = r'============ free ============.*?Mem:\s+(\d+)\s+(\d+)\s+(\d+)'
#         match = re.search(pattern, content, re.DOTALL)
        
#         if not match:
#             # Debug: Let's see what's actually in the file
#             print("Pattern not found. Looking for 'free' section...")
#             if "============ free ============" in content:
#                 print("Found 'free' section header")
#                 # Extract just that section for debugging
#                 idx = content.find("============ free ============")
#                 print(content[idx:idx+300])
#             else:
#                 print("'free' section header not found!")
#             return {"error": "Could not parse memory information from sysstatus.txt"}
        
#         total = int(match.group(1))
#         used = int(match.group(2))
#         free = int(match.group(3))
        
#         print(f"Parsed values - Total: {total}, Used: {used}, Free: {free}")
        
#         # Return the JSON response
#         return {
#             "ip_address": ip_address,
#             "zip_id": zip_id,
#             "memory": {
#                 "total": total,
#                 "used": used,
#                 "free": free,
#                 "unit": "KB"
#             }
#         }
    
#     except Exception as e:
#         print(f"Exception occurred: {str(e)}")
#         import traceback
#         traceback.print_exc()
#         return {"error": str(e)}


# # Test
# print("Memory Summary Test:")
# result = memory_summary("192.168.0.4")
# print(result)



# def check_usb_status():
#     """Read current USB status from the result file"""
#     import json
#     import os
    
#     SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
#     TARGET_FILE = os.path.join(SCRIPT_DIR, "target_pi.txt")
#     RESULT_FILE = os.path.join(SCRIPT_DIR, "usb_check_result.json")
    
#     # Load IP to RMA mapping
#     ip_to_key = {}
#     try:
#         with open(TARGET_FILE, "r") as f:
#             for line in f:
#                 line = line.strip()
#                 if ":" in line:
#                     ip, key = line.split(":", 1)
#                     ip_to_key[ip.strip()] = key.strip()
#     except Exception as e:
#         return {"success": False, "error": f"Failed to read target file: {e}"}
    
#     # Read current status from result file
#     try:
#         if not os.path.exists(RESULT_FILE):
#             return {"success": False, "error": "USB check result file not found"}
            
#         with open(RESULT_FILE, "r") as f:
#             data = json.load(f)
        
#         # Map IPs to RMA keys
#         mapped = {}
#         for ip, status in data.items():
#             mapped_key = ip_to_key.get(ip, ip)
#             mapped[mapped_key] = status
        
#         return {"success": True, "data": mapped}
        
#     except Exception as e:
#         return {"success": False, "error": str(e)}

# def start_usb_check_script():
#     """Start the USB check script in background"""
#     import subprocess
#     import os
    
#     SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
#     SCRIPT_PATH = os.path.join(SCRIPT_DIR, "check_usb_connected.sh")
    
#     try:
#         # Start script in background
#         process = subprocess.Popen(
#             ["bash", "-u", SCRIPT_PATH],
#             cwd=SCRIPT_DIR,
#             stdout=subprocess.PIPE,
#             stderr=subprocess.PIPE
#         )
#         return {"success": True, "process": process}
#     except Exception as e:
#         return {"success": False, "error": str(e)}

# # Test current status
# print("Current USB Status:")
# print(check_usb_status())

# # Test starting the script
# print("\nStarting USB check script:")
# script_result = start_usb_check_script()
# print(script_result)

# if script_result.get("success"):
#     import time
#     print("\nWaiting for script to generate results...")
    
#     # Check status every 2 seconds for 10 seconds
#     for i in range(5):
#         time.sleep(2)
#         status = check_usb_status()
#         print(f"Check {i+1}: {status}")
        
#         if status.get("success"):
#             data = status.get("data", {})
#             reachable = {k: v for k, v in data.items() if v != "unreachable"}
#             if reachable and all(v == "true" for v in reachable.values()):
#                 print("All devices connected!")
#                 break

# def check_ready_logging_status():
#     """Check the current ready-for-logging status by running the script"""
#     import subprocess
#     import json
#     import os
    
#     SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
#     SCRIPT_PATH = os.path.join(SCRIPT_DIR, "get_ready_log.sh")
    
#     try:
#         # Run the script and get output
#         result = subprocess.run(
#             ["bash", SCRIPT_PATH],
#             cwd=SCRIPT_DIR,
#             capture_output=True,
#             text=True,
#             timeout=30
#         )
        
#         # Parse JSON from entire stdout (handles multi-line JSON)
#         try:
#             data = json.loads(result.stdout)
#             return {"success": True, "data": data}
#         except json.JSONDecodeError:
#             # Fallback: try to find JSON in output lines
#             output_lines = result.stdout.strip().split('\n')
#             for line in output_lines:
#                 if line.strip().startswith('{'):
#                     try:
#                         data = json.loads(line.strip())
#                         return {"success": True, "data": data}
#                     except json.JSONDecodeError:
#                         continue
#             return {"success": False, "error": "No valid JSON output found"}
            
#     except subprocess.TimeoutExpired:
#         return {"success": False, "error": "Script timeout"}
#     except Exception as e:
#         return {"success": False, "error": str(e)}

# print(check_ready_logging_status())



# import os
# import json
# import re
# from pathlib import Path
# from datetime import datetime

# # # Configuration - Update these paths as needed
# LOCAL_REPORTS_DIR = "/home/rma-admin/Project/RMA-TEST-REPORT-AUTOMATION/local_json"
# # TARGET_DIR = "/path/to/Target"  # Update this


# def get_target_path():
#     """
#     Automatically detect the correct Target path based on environment
#     """
#     # Check if running in Docker
#     # if os.getenv("RUNNING_IN_DOCKER") == "1":
#     #     # Docker environment - use mounted path
#     #     return "/app/Target"
#     # else:
#         # Local environment - use absolute path
#         # Try to find Target folder relative to this file
#     current_dir = os.path.dirname(os.path.abspath(__file__))
#     # If script is in project root, Target is directly adjacent
#     return os.path.join(current_dir, "Target")

# def load_usb_state():
#     """Load USB state - modify as needed"""
#     # Replace with your actual USB state loading logic
#     return "unknown"

# def extract_fsan_serial(zip_id):
#     """Extract serial number from zip_id"""
#     # Add your logic here
#     return zip_id  # Default to zip_id if no extraction logic

# def get_product_label(zip_id):
#     """Get product label from zip_id"""
#     # Add your logic here
#     return "Unknown Product"

# def get_reset_note(zip_id):
#     """Get reset note for zip_id"""
#     # Add your logic here
#     return "—"

# def dashboard_standalone():
#     """
#     Scans Target directory and local_json to build comprehensive report data.
#     Returns list of report entries with all fields populated.
#     """
#     target_dir = Path(get_target_path())
#     report_entries = []
#     print("this is :",target_dir)
    
#     # Get USB state
#     usb_state = load_usb_state()
#     print("Running standalone dashboard scan...")
    
#     try:
#         # First, scan Target directory to find all IP/zip_id combinations
#         target_logs = {}  # zip_id -> ip mapping
        
#         if target_dir.exists():
#             for ip_folder in target_dir.iterdir():
#                 if not ip_folder.is_dir():
#                     continue
                
#                 ip_address = ip_folder.name
                
#                 # Check if it's a valid IP format
#                 if not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", ip_address):
#                     continue
                
#                 # Look for subdirectories (zip IDs)
#                 for zip_dir in ip_folder.iterdir():
#                     if zip_dir.is_dir():
#                         zip_id = zip_dir.name
#                         target_logs[zip_id] = {
#                             "ip": ip_address,
#                             "path": str(zip_dir)
#                         }
        
#         print(f"Found {len(target_logs)} zip_ids in Target directory")
        
#         # Now process each zip_id found in local_json
#         if os.path.exists(LOCAL_REPORTS_DIR):
#             for zip_id in os.listdir(LOCAL_REPORTS_DIR):
#                 zip_folder = os.path.join(LOCAL_REPORTS_DIR, zip_id)
#                 if not os.path.isdir(zip_folder):
#                     continue
                
#                 # Load JSON files
#                 system_json_path = os.path.join(zip_folder, "system_summary.json")
#                 cert_flag_path = os.path.join(zip_folder, "certificate_flag.json")
#                 chip_path = os.path.join(zip_folder, "chip_status.json")
#                 sysinfo_path = os.path.join(zip_folder, "sysinfo_summary.json")
                
#                 # Initialize defaults
#                 product_type = "N/A"
#                 timestamp = "N/A"
#                 status_icon = "❌"
#                 reason = "—"
#                 reset_note = "—"
#                 serial_number = "—"
                
#                 # Check if this zip_id exists in Target folder
#                 if zip_id not in target_logs:
#                     status_icon = "❌"
#                     reason = "Log folder not found in Target directory"
                
#                 # Extract serial number
#                 serial_number = extract_fsan_serial(zip_id)
                
#                 # 1. Determine status and reason from certificate_flag
#                 if os.path.exists(cert_flag_path):
#                     with open(cert_flag_path, "r") as f:
#                         cert_flag = json.load(f)
#                     display_certificate = cert_flag.get("display_certificate", True)
                    
#                     # Only set to success if folder exists in Target
#                     if zip_id in target_logs:
#                         status_icon = "✅" if display_certificate else "❌"
                    
#                     if not display_certificate:
#                         reason = cert_flag.get("fail_reason") or cert_flag.get("reason") or "Reason not available"
                
#                 # 2. If reason still not useful, try chip_status.json
#                 if reason in ["—", "Reason not available", ""] and os.path.exists(chip_path):
#                     with open(chip_path, "r") as cf:
#                         chip_data = json.load(cf)
#                         for component, info in chip_data.items():
#                             if not info.get("status", True):
#                                 reason = info.get("context", f"{component} failed")
#                                 break
                
#                 # 3. Load product/timestamp from system_summary
#                 if os.path.exists(system_json_path):
#                     with open(system_json_path, 'r') as f:
#                         system_data = json.load(f)
#                         product_type = get_product_label(zip_id)
#                         ts_raw = system_data.get("Generated Timestamp") or os.path.getmtime(system_json_path)
#                         timestamp = datetime.fromtimestamp(ts_raw).strftime("%Y-%m-%d %H:%M:%S") if isinstance(ts_raw, (int, float)) else ts_raw
                        
#                         if reason in ["—", "Reason not available", ""]:
#                             reason = system_data.get("Reason", "—")
                        
#                         reset_note = get_reset_note(zip_id)
                
#                 # Get IP address if this zip_id exists in Target
#                 ip_address = target_logs.get(zip_id, {}).get("ip", "—")
                
#                 report_entries.append({
#                     "zip_id": zip_id,
#                     "ip": ip_address,
#                     "product": product_type,
#                     "timestamp": timestamp,
#                     "status_icon": status_icon,
#                     "reason": reason,
#                     "reset_note": reset_note,
#                     "usb_state": usb_state,
#                     "serial_number": serial_number
#                 })
        
#         print(f"Processed {len(report_entries)} reports")
#         return {
#             "ok": True,
#             "reports": report_entries
#         }
        
#     except Exception as e:
#         print(f"Error: {e}")
#         import traceback
#         traceback.print_exc()
#         return {
#             "ok": False,
#             "error": str(e),
#             "reports": []
#         }


# if __name__ == "__main__":
#     # Run the function
#     result = dashboard_standalone()
    
#     # Print results
#     if result["ok"]:
#         print("\n" + "="*80)
#         print("DASHBOARD REPORT")
#         print("="*80)
        
#         for entry in result["reports"]:
#             print(f"\nZip ID: {entry['zip_id']}")
#             print(f"  IP: {entry['ip']}")
#             print(f"  Product: {entry['product']}")
#             print(f"  Serial: {entry['serial_number']}")
#             print(f"  Timestamp: {entry['timestamp']}")
#             print(f"  Status: {entry['status_icon']}")
#             print(f"  Reason: {entry['reason']}")
#             print(f"  Reset Note: {entry['reset_note']}")
#             print(f"  USB State: {entry['usb_state']}")
        
#         print("\n" + "="*80)
#         print(f"Total Reports: {len(result['reports'])}")
        
#         # Optionally save to JSON file
#         output_file = "dashboard_report.json"
#         with open(output_file, "w") as f:
#             json.dump(result, f, indent=2)
#         print(f"Report saved to: {output_file}")
#     else:
#         print(f"Error: {result['error']}")


# import os

# def get_target_path():
#     """Automatically detect the correct Target path based on environment"""
#     if os.getenv("RUNNING_IN_DOCKER") == "1":
#         return "/app/Target"
#     else:
#         # Get the directory where this script is located (project root)
#         project_root = os.path.dirname(os.path.abspath(__file__))
#         target_path = os.path.join(project_root, "Target")
#         return target_path

# print(get_target_path())

# import asyncio

# SERVICE_TIMER = "router-sync.timer"

# async def run_systemctl_command(command: str):
#     """
#     Runs a systemctl command (start/stop) asynchronously with sudo password.
#     """
#     try:
#         print("inside service command")
        
#         proc = await asyncio.create_subprocess_exec(
#             "sudo", "-S", "systemctl", command, SERVICE_TIMER,
#             stdin=asyncio.subprocess.PIPE,
#             stdout=asyncio.subprocess.PIPE,
#             stderr=asyncio.subprocess.PIPE
#         )
#         print("executed service command")
        
#         stdout, stderr = await proc.communicate(input=b'RmaAdmin@123\n')
#         print("password sent")
        
#         if proc.returncode != 0:
#             error_msg = f"Failed to {command} {SERVICE_TIMER}: {stderr.decode().strip()}"
#             print(f"[Systemctl] {error_msg}")
#             return {"success": False, "error": error_msg}
        
#         print(f"[Systemctl] Successfully {command}ed {SERVICE_TIMER}")
#         return {"success": True, "output": stdout.decode().strip()}
    
#     except Exception as e:
#         print(f"[Systemctl] Exception: {e}")
#         return {"success": False, "error": str(e)}


# # -------- RUN AS STANDALONE -------- #

# if __name__ == "__main__":
#     result = asyncio.run(run_systemctl_command("stop"))
#     print(result)


# #!/usr/bin/env python3
# """
# Standalone debugging script for ready_for_logging status
# Tests the get_ready_log.sh script and validates its output
# """

# import subprocess
# import json
# import os
# import sys
# from pathlib import Path

# # Configuration - UPDATE THESE PATHS
# SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# SCRIPT_PATH = os.path.join(SCRIPT_DIR, "get_ready_log.sh")

# # Colors for terminal output
# class Colors:
#     HEADER = '\033[95m'
#     BLUE = '\033[94m'
#     CYAN = '\033[96m'
#     GREEN = '\033[92m'
#     YELLOW = '\033[93m'
#     RED = '\033[91m'
#     END = '\033[0m'
#     BOLD = '\033[1m'

# def print_header(text):
#     print(f"\n{Colors.BOLD}{Colors.HEADER}{'='*60}{Colors.END}")
#     print(f"{Colors.BOLD}{Colors.HEADER}{text}{Colors.END}")
#     print(f"{Colors.BOLD}{Colors.HEADER}{'='*60}{Colors.END}\n")

# def print_success(text):
#     print(f"{Colors.GREEN}✓ {text}{Colors.END}")

# def print_error(text):
#     print(f"{Colors.RED}✗ {text}{Colors.END}")

# def print_warning(text):
#     print(f"{Colors.YELLOW}⚠ {text}{Colors.END}")

# def print_info(text):
#     print(f"{Colors.CYAN}ℹ {text}{Colors.END}")

# def check_script_exists():
#     """Check if the get_ready_log.sh script exists"""
#     print_header("1. Checking Script File")
    
#     if os.path.exists(SCRIPT_PATH):
#         print_success(f"Script found: {SCRIPT_PATH}")
        
#         # Check if executable
#         if os.access(SCRIPT_PATH, os.X_OK):
#             print_success("Script is executable")
#         else:
#             print_warning("Script is not executable")
#             print_info(f"Run: chmod +x {SCRIPT_PATH}")
        
#         # Show first few lines
#         print(f"\n{Colors.BOLD}First 10 lines of script:{Colors.END}")
#         try:
#             with open(SCRIPT_PATH, 'r') as f:
#                 for i, line in enumerate(f, 1):
#                     if i <= 10:
#                         print(f"  {i:2d}: {line.rstrip()}")
#                     else:
#                         break
#         except Exception as e:
#             print_error(f"Could not read script: {e}")
        
#         return True
#     else:
#         print_error(f"Script not found: {SCRIPT_PATH}")
#         print_info("Please update SCRIPT_PATH in this debug script")
#         return False

# def run_script_raw():dsa
#     """Run the script and capture raw output"""
#     print_header("2. Running Script - Raw Output")
    
#     try:
#         result = subprocess.run(
#             ["bash", SCRIPT_PATH],
#             cwd=SCRIPT_DIR,
#             capture_output=True,
#             text=True,
#             timeout=30
#         )
        
#         print(f"{Colors.BOLD}Return Code:{Colors.END} {result.returncode}")
        
#         print(f"\n{Colors.BOLD}STDOUT (raw):{Colors.END}")
#         print("---START---")
#         print(result.stdout)
#         print("---END---")
        
#         print(f"\n{Colors.BOLD}STDERR (raw):{Colors.END}")
#         if result.stderr:
#             print("---START---")
#             print(result.stderr)
#             print("---END---")
#         else:
#             print("(empty)")
        
#         return result
    
#     except subprocess.TimeoutExpired:
#         print_error("Script timeout (30s)")
#         return None
#     except Exception as e:
#         print_error(f"Failed to run script: {e}")
#         return None

# def parse_json_output(result):
#     """Attempt to parse JSON from script output"""
#     print_header("3. Parsing JSON Output")
    
#     if not result or not result.stdout:
#         print_error("No output to parse")
#         return None
    
#     # Method 1: Parse entire stdout
#     print(f"{Colors.BOLD}Method 1: Parse entire stdout as JSON{Colors.END}")
#     try:
#         data = json.loads(result.stdout)
#         print_success("Successfully parsed entire stdout as JSON")
#         return data
#     except json.JSONDecodeError as e:
#         print_warning(f"Failed to parse entire stdout: {e}")
    
#     # Method 2: Parse line by line
#     print(f"\n{Colors.BOLD}Method 2: Parse line-by-line{Colors.END}")
#     output_lines = result.stdout.strip().split('\n')
    
#     for i, line in enumerate(output_lines, 1):
#         print(f"  Line {i}: {line[:80]}{'...' if len(line) > 80 else ''}")
        
#         if line.strip().startswith('{'):
#             try:
#                 data = json.loads(line.strip())
#                 print_success(f"Successfully parsed JSON from line {i}")
#                 return data
#             except json.JSONDecodeError:
#                 print_warning(f"Line {i} looks like JSON but failed to parse")
    
#     print_error("No valid JSON found in output")
#     return None

# def analyze_parsed_data(data):
#     """Analyze the parsed JSON data"""
#     print_header("4. Analyzing Parsed Data")
    
#     if not data:
#         print_error("No data to analyze")
#         return
    
#     print(f"{Colors.BOLD}Data structure:{Colors.END}")
#     print(json.dumps(data, indent=2))
    
#     print(f"\n{Colors.BOLD}IP Address Status Summary:{Colors.END}")
#     print(f"{'IP Address':<20} {'Status':<15} {'Notes'}")
#     print("-" * 60)
    
#     for ip, status in data.items():
#         status_color = Colors.GREEN if status == "true" else Colors.RED if status == "false" else Colors.YELLOW
#         status_symbol = "✓" if status == "true" else "✗" if status == "false" else "?"
        
#         notes = ""
#         if status == "unreachable":
#             notes = "(device unreachable)"
#         elif status == "true":
#             notes = "(ready for logging)"
#         elif status == "false":
#             notes = "(NOT ready for logging)"
        
#         print(f"{ip:<20} {status_color}{status_symbol} {status:<13}{Colors.END} {notes}")
    
#     # Statistics
#     total = len(data)
#     ready = sum(1 for s in data.values() if s == "true")
#     not_ready = sum(1 for s in data.values() if s == "false")
#     unreachable = sum(1 for s in data.values() if s == "unreachable")
    
#     print(f"\n{Colors.BOLD}Statistics:{Colors.END}")
#     print(f"  Total IPs:     {total}")
#     print(f"  Ready:         {Colors.GREEN}{ready}{Colors.END}")
#     print(f"  Not Ready:     {Colors.RED}{not_ready}{Colors.END}")
#     print(f"  Unreachable:   {Colors.YELLOW}{unreachable}{Colors.END}")

# def test_specific_ip(ip_address):
#     """Test a specific IP address in detail"""
#     print_header(f"5. Testing Specific IP: {ip_address}")
    
#     print_info("Running script and filtering for this IP...")
    
#     try:
#         result = subprocess.run(
#             ["bash", SCRIPT_PATH],
#             cwd=SCRIPT_DIR,
#             capture_output=True,
#             text=True,
#             timeout=30
#         )
        
#         # Parse output
#         try:
#             data = json.loads(result.stdout)
#             if ip_address in data:
#                 status = data[ip_address]
#                 print(f"\n{Colors.BOLD}Status for {ip_address}:{Colors.END} {status}")
                
#                 if status == "true":
#                     print_success("Device is ready for logging")
#                 elif status == "false":
#                     print_error("Device is NOT ready for logging")
#                     print_warning("Possible reasons:")
#                     print("  - The ready-for-logging indicator file doesn't exist")
#                     print("  - The file exists but contains 'false'")
#                     print("  - Permission issues reading the file")
#                     print("  - Script logic error")
#                 elif status == "unreachable":
#                     print_warning("Device is unreachable (ping failed)")
                
#                 return status
#             else:
#                 print_error(f"IP {ip_address} not found in script output")
#                 print_info(f"Available IPs: {', '.join(data.keys())}")
#         except json.JSONDecodeError:
#             print_error("Could not parse script output as JSON")
    
#     except Exception as e:
#         print_error(f"Test failed: {e}")
    
#     return None

# def check_implementation_in_code():
#     """Show how the function is used in the main code"""
#     print_header("6. Implementation Check")
    
#     print(f"{Colors.BOLD}The check_ready_logging_status() function:{Colors.END}")
#     print("""
# def check_ready_logging_status():
#     result = subprocess.run(
#         ["bash", SCRIPT_PATH],
#         cwd=SCRIPT_DIR,
#         capture_output=True,
#         text=True,
#         timeout=30
#     )
    
#     # Parse JSON from entire stdout
#     try:
#         data = json.loads(result.stdout)
#         return {"success": True, "data": data}
#     except json.JSONDecodeError:
#         # Fallback: try to find JSON in output lines
#         ...
#     """)
    
#     print(f"\n{Colors.BOLD}Key points to check:{Colors.END}")
#     print("  1. Does get_ready_log.sh output valid JSON?")
#     print("  2. Is the JSON format: {\"ip1\": \"true/false/unreachable\", ...}?")
#     print("  3. Are IP addresses in the output matching expected IPs?")
#     print("  4. Is 'true' a string, not a boolean?")

# def main():
#     print(f"{Colors.BOLD}{Colors.CYAN}")
#     print("╔════════════════════════════════════════════════════════════╗")
#     print("║   Ready-for-Logging Status Debugger                        ║")
#     print("╚════════════════════════════════════════════════════════════╝")
#     print(Colors.END)
    
#     # Step 1: Check script exists
#     if not check_script_exists():
#         return 1
    
#     # Step 2: Run script and get raw output
#     result = run_script_raw()
#     if not result:
#         return 1
    
#     # Step 3: Parse JSON
#     data = parse_json_output(result)
    
#     # Step 4: Analyze data
#     if data:
#         analyze_parsed_data(data)
    
#     # Step 5: Test specific IP if provided
#     if len(sys.argv) > 1:
#         test_ip = sys.argv[1]
#         test_specific_ip(test_ip)
#     else:
#         print(f"\n{Colors.BOLD}Tip:{Colors.END} Run with IP address to test specific device:")
#         print(f"  python3 {sys.argv[0]} <IP_ADDRESS>")
    
#     # Step 6: Implementation notes
#     check_implementation_in_code()
    
#     print(f"\n{Colors.BOLD}{Colors.GREEN}Debug complete!{Colors.END}")
#     return 0

# if __name__ == "__main__":
#     sys.exit(main())




# def load_ip_to_rma_mapping():
#     """
#     Loads the IP to RMA_DROP mapping from target_pi.txt
#     Returns: Dict with IP as key and RMA_DROP name as value
#     Example: {"192.168.0.14": "RMA_DROP_CABLE01"}
#     """
#     mapping = {}
#     try:
#         with open(MAPPING_FILE, 'r') as f:
#             for line in f:
#                 line = line.strip()
#                 if line and ':' in line:
#                     ip, rma_drop = line.split(':', 1)
#                     mapping[ip.strip()] = rma_drop.strip()
#         print(f"[Mapping] Loaded {len(mapping)} IP-to-RMA mappings")
#         return mapping
#     except Exception as e:
#         print(f"[Mapping] Error loading mapping file: {e}")
#         return {}

# print(load_ip_to_rma_mapping())

import os
import sys
import shutil
from pathlib import Path

BASE_DIR = Path(os.path.dirname(os.path.abspath(__file__)))  # Project root
TARGET_FOLDER = BASE_DIR / "Target"

def process_logs_for_ip(ip_address: str) -> bool:
    """
    Process logs and generate JSON files for a specific IP address.
    Returns True if successful, False otherwise.
    """
    import subprocess
    
    print(f"🔍 [DEBUG] Starting process_logs_for_ip for {ip_address}")
    
    # Use TARGET_FOLDER
    target_folder = TARGET_FOLDER
    print(f"✅ [DEBUG] Using TARGET_FOLDER: {target_folder}")
    
    # Get the target path for this IP
    target_path = os.path.join(target_folder, ip_address)
    print(f"🔍 [DEBUG] Target path: {target_path}")
    print(f"🔍 [DEBUG] Target path exists: {os.path.exists(target_path)}")
    
    if not os.path.exists(target_path):
        print(f"⚠️ Target path not found: {target_path}")
        return False
    
    # Find the zip_id folder
    try:
        subdirs = [d for d in os.listdir(target_path) if os.path.isdir(os.path.join(target_path, d))]
        
        if not subdirs:
            print(f"⚠️ No subdirectory found in {target_path}")
            return False
        
        # Sort by creation time - oldest first (the one that appeared first)
        subdirs_with_time = [(d, os.path.getctime(os.path.join(target_path, d))) for d in subdirs]
        subdirs_sorted = sorted(subdirs_with_time, key=lambda x: x[1])
        subdirs_sorted_names = [d[0] for d in subdirs_sorted]
        
        print(f"🔍 [DEBUG] Found subdirectories (by creation time): {subdirs_sorted_names}")
        
        if len(subdirs_sorted_names) > 1:
            print(f"⚠️ [WARNING] Multiple subdirectories found")
            print(f"⚠️ [WARNING] Using the FIRST one created: {subdirs_sorted_names[0]}")
        
        zip_id = subdirs_sorted_names[0]  # Take the oldest folder (first created)
        full_target_path = os.path.join(target_path, zip_id)
        print(f"✅ [DEBUG] Using zip_id: {zip_id}")
        print(f"✅ [DEBUG] Full target path: {full_target_path}")
        
        # List contents
        try:
            contents = os.listdir(full_target_path)
            print(f"🔍 [DEBUG] Contents of {full_target_path}: {contents[:10]}")
        except Exception as e:
            print(f"⚠️ [DEBUG] Could not list contents: {e}")
        
    except Exception as e:
        print(f"⚠️ Error finding zip_id folder: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    print(f"🔄 Processing logs for {ip_address} at {full_target_path}")
    
    # Define scripts to run
    scripts = [
        "chip_status_parser.py",
        "mem_process.py", 
        "net_process.py",
        "extract_interfaces.py",
        "extract_sysinfo_fields.py",
        "extract_device_info.py",
        "generate_cert_flag.py"
    ]
    
    # Scripts directory is BASE_DIR (project root)
    scripts_dir = str(BASE_DIR)
    print(f"🔍 [DEBUG] Scripts directory: {scripts_dir}")
    print(f"🔍 [DEBUG] Scripts directory exists: {os.path.exists(scripts_dir)}")
    
    # Determine correct python command (python3 or python)
    python_cmd = shutil.which("python3") or shutil.which("python") or "python3"
    print(f"🔍 [DEBUG] Using python command: {python_cmd}")
    
    # Run all processing scripts
    all_success = True
    
    for script in scripts:
        script_path = os.path.join(scripts_dir, script)
        print(f"\n🔍 [DEBUG] Checking script: {script_path}")
        print(f"🔍 [DEBUG] Script exists: {os.path.exists(script_path)}")
        
        if os.path.exists(script_path):
            try:
                print(f"▶️ [DEBUG] Running {script} for {ip_address}...")
                result = subprocess.run(
                    [python_cmd, script_path, full_target_path, full_target_path], 
                    capture_output=True,
                    text=True,
                    timeout=60
                )
                
                print(f"🔍 [DEBUG] {script} return code: {result.returncode}")
                if result.stdout:
                    print(f"📄 [DEBUG] {script} stdout: {result.stdout[:500]}")
                if result.stderr:
                    print(f"⚠️ [DEBUG] {script} stderr: {result.stderr[:500]}")
                
                if result.returncode != 0:
                    print(f"⚠️ Script {script} failed for {ip_address}: {result.stderr}")
                    all_success = False
                else:
                    print(f"✅ Script {script} completed for {ip_address}")
            except subprocess.TimeoutExpired:
                print(f"⚠️ Script {script} timed out for {ip_address}")
                all_success = False
            except Exception as e:
                print(f"⚠️ Error running {script} for {ip_address}: {e}")
                import traceback
                traceback.print_exc()
                all_success = False
        else:
            print(f"⚠️ Script not found: {script_path}")
            # List what's actually in the scripts directory
            try:
                available = [f for f in os.listdir(scripts_dir) if f.endswith('.py')]
                print(f"🔍 [DEBUG] Available .py files in {scripts_dir}: {available[:20]}")
            except:
                pass
            all_success = False
    
    # Verify that JSON files were created
    expected_json_files = [
        "system_summary.json",
        "chip_status.json",
        "device_combined_summary.json",
        "certificate_flag.json",
        "nets_summary.json",
        "network_interfaces.json",
        "sysinfo_summary.json"
    ]
    
    print(f"\n🔍 [DEBUG] Checking for generated JSON files...")
    for json_file in expected_json_files:
        json_path = os.path.join(full_target_path, json_file)
        exists = os.path.exists(json_path)
        print(f"{'✅' if exists else '❌'} [DEBUG] {json_file}: {exists}")
        
        if not exists:
            print(f"⚠️ Expected JSON file not created: {json_path}")
            all_success = False
    
    if all_success:
        print(f"\n✅ All JSONs generated successfully for {ip_address}")
    else:
        print(f"\n⚠️ Some JSONs failed to generate for {ip_address}")
    
    return all_success


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ip_address = sys.argv[1]
    else:
        ip_address = "192.168.0.10"  # Default
    
    result = process_logs_for_ip(ip_address)
    print(f"\nResult: {result}")
    sys.exit(0 if result else 1)
