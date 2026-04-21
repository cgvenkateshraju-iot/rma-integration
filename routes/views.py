
# from fastapi import APIRouter, HTTPException
# from fastapi.responses import JSONResponse
# import os, json

# router = APIRouter()

# def get_target_path():
#     """Automatically detect the correct Target path based on environment"""
#     if os.getenv("RUNNING_IN_DOCKER") == "1":
#         return "/app/Target"
#     else:
#         # Get the directory where this script is located
#         current_dir = os.path.dirname(os.path.abspath(__file__))  # routes/
#         project_root = os.path.dirname(current_dir)  # RMA-TEST-REPORT-AUTOMATION/
#         target_path = os.path.join(project_root, "Target")
#         return target_path

# BASE_TARGET_PATH = get_target_path()

# print(f"🔍 RUNNING_IN_DOCKER: {os.getenv('RUNNING_IN_DOCKER')}")
# print(f"🔍 BASE_TARGET_PATH: {BASE_TARGET_PATH}")
# print(f"🔍 BASE_TARGET_PATH exists: {os.path.exists(BASE_TARGET_PATH)}")

# def process_logs_and_generate_json(target_path):
#     """Run all processing scripts and return generated JSON data"""
#     import subprocess

#     print("running scripts")
    
#     scripts = [
#         "chip_status_parser.py",
#         "mem_process.py", 
#         "net_process.py",
#         "extract_interfaces.py",
#         "extract_sysinfo_fields.py",
#         "extract_device_info.py",
#         "generate_cert_flag.py"
#     ]
    
#     # Determine scripts directory
#     if os.getenv("RUNNING_IN_DOCKER") == "1":
#         scripts_dir = "/app"
#     else:
#         current_dir = os.path.dirname(os.path.abspath(__file__))
#         app_dir = os.path.dirname(current_dir)
#         scripts_dir = os.path.dirname(app_dir)
    
#     # Run all processing scripts
#     for script in scripts:
#         script_path = os.path.join(scripts_dir, script)
#         if os.path.exists(script_path):
#             result = subprocess.run(
#                 ["python", script_path, target_path, target_path], 
#                 capture_output=True,
#                 text=True
#             )
#             if result.returncode != 0:
#                 print(f"⚠️ Script {script} failed: {result.stderr}")
#         else:
#             print(f"⚠️ Script not found: {script_path}")
    
#     # Load all generated JSON files
#     json_files = {
#         "system_summary": "system_summary.json",
#         "chip_status": "chip_status.json",
#         "device_summary": "device_combined_summary.json",
#         "file_status": "certificate_flag.json",
#         "nets_summary": "nets_summary.json",
#         "network_interfaces": "network_interfaces.json",
#         "sysinfo_summary": "sysinfo_summary.json"
#     }
    
#     result = {}
#     for key, filename in json_files.items():
#         json_path = os.path.join(target_path, filename)
#         if os.path.exists(json_path):
#             with open(json_path) as f:
#                 result[key] = json.load(f)
#         else:
#             result[key] = {"error": f"{filename} not generated"}
    
#     return result

# @router.get("/report/{ip_address}/{zip_id}/process_all", response_class=JSONResponse)
# def process_and_return_all_data(ip_address: str, zip_id: str):
#     target_path = os.path.join(BASE_TARGET_PATH, ip_address, zip_id)
#     print(f"🔍 Computed target_path: {target_path}")
#     print(f"🔍 Target path exists: {os.path.exists(target_path)}")
    
#     if not os.path.exists(target_path):
#         try:
#             available_folders = []
#             base_exists = os.path.exists(BASE_TARGET_PATH)
            
#             if base_exists:
#                 all_items = os.listdir(BASE_TARGET_PATH)
#                 for item in all_items:
#                     item_path = os.path.join(BASE_TARGET_PATH, item)
#                     if os.path.isdir(item_path):
#                         available_folders.append(item)
#                         # List subdirectories
#                         try:
#                             sub_items = os.listdir(item_path)
#                             print(f"📁 {item}/ contains: {sub_items[:5]}")  # Show first 5
#                         except:
#                             pass
            
#             error_msg = f"Target folder not found: {target_path}. BASE_TARGET_PATH: {BASE_TARGET_PATH}. BASE exists: {base_exists}. All items: {all_items if base_exists else 'N/A'}. Available folders: {available_folders}"
#         except Exception as e:
#             error_msg = f"Target folder not found: {target_path}. BASE_TARGET_PATH: {BASE_TARGET_PATH}. Error: {str(e)}"
        
#         raise HTTPException(status_code=404, detail=error_msg)
    
#     all_data = process_logs_and_generate_json(target_path)
#     return JSONResponse(all_data)


from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
import os, json

router = APIRouter()

def get_target_path():
    """Automatically detect the correct Target path based on environment"""
    if os.getenv("RUNNING_IN_DOCKER") == "1":
        return "/app/Target"
    else:
        # Get the directory where this script is located
        current_dir = os.path.dirname(os.path.abspath(__file__))  # routes/
        project_root = os.path.dirname(current_dir)  # RMA-TEST-REPORT-AUTOMATION/
        target_path = os.path.join(project_root, "Target")
        return target_path

BASE_TARGET_PATH = get_target_path()

print(f"🔍 RUNNING_IN_DOCKER: {os.getenv('RUNNING_IN_DOCKER')}")
print(f"🔍 BASE_TARGET_PATH: {BASE_TARGET_PATH}")
print(f"🔍 BASE_TARGET_PATH exists: {os.path.exists(BASE_TARGET_PATH)}")

def process_logs_and_generate_json(target_path):
    """Run all processing scripts and return generated JSON data"""
    import subprocess

    print("running scripts")
    
    scripts = [
        "chip_status_parser.py",
        "mem_process.py", 
        "net_process.py",
        "interface_mac_parser.py",  # ✅ ADDED THIS
        "extract_interfaces.py",
        "extract_sysinfo_fields.py",
        "extract_device_info.py",
        "generate_cert_flag.py"
    ]
    
    # Determine scripts directory
    if os.getenv("RUNNING_IN_DOCKER") == "1":
        scripts_dir = "/app"
    else:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        app_dir = os.path.dirname(current_dir)
        scripts_dir = os.path.dirname(app_dir)
    
    # Run all processing scripts
    for script in scripts:
        script_path = os.path.join(scripts_dir, script)
        if os.path.exists(script_path):
            print(f"🔄 Running {script}...")
            result = subprocess.run(
                ["python", script_path, target_path, target_path], 
                capture_output=True,
                text=True
            )
            if result.returncode != 0:
                print(f"⚠️ Script {script} failed: {result.stderr}")
            else:
                print(f"✅ {script} completed")
                if result.stdout:
                    print(f"   Output: {result.stdout}")
        else:
            print(f"⚠️ Script not found: {script_path}")
    
    # Load all generated JSON files
    json_files = {
        "system_summary": "system_summary.json",
        "chip_status": "chip_status.json",
        "device_summary": "device_combined_summary.json",
        "certificate_flag": "certificate_flag.json",
        "nets_summary": "nets_summary.json",
        "network_interfaces": "network_interfaces.json",
        "sysinfo_summary": "sysinfo_summary.json",
        "interfaces_mac": "interfaces_mac.json"  # ✅ ADDED THIS
    }
    
    result = {}
    for key, filename in json_files.items():
        json_path = os.path.join(target_path, filename)
        
        # Check if file exists and handle empty files
        if os.path.exists(json_path):
            try:
                # Check if file is empty
                if os.path.getsize(json_path) == 0:
                    print(f"⚠️ File {filename} is empty, creating empty JSON")
                    result[key] = {}
                    # Write empty JSON to the file
                    with open(json_path, 'w') as f:
                        json.dump({}, f)
                else:
                    # Try to load the JSON
                    with open(json_path) as f:
                        result[key] = json.load(f)
            except json.JSONDecodeError as e:
                print(f"⚠️ Invalid JSON in {filename}: {e}, creating empty JSON")
                result[key] = {}
                # Overwrite with empty JSON
                with open(json_path, 'w') as f:
                    json.dump({}, f)
            except Exception as e:
                print(f"⚠️ Error reading {filename}: {e}")
                result[key] = {"error": f"Error reading {filename}: {str(e)}"}
        else:
            print(f"⚠️ File {filename} not found, creating empty JSON")
            result[key] = {}
            # Create the file with empty JSON
            try:
                with open(json_path, 'w') as f:
                    json.dump({}, f)
            except Exception as e:
                print(f"⚠️ Could not create {filename}: {e}")
    
    return result

@router.get("/report/{ip_address}/{zip_id}/process_all", response_class=JSONResponse)
def process_and_return_all_data(ip_address: str, zip_id: str):
    target_path = os.path.join(BASE_TARGET_PATH, ip_address, zip_id)
    print(f"🔍 Computed target_path: {target_path}")
    print(f"🔍 Target path exists: {os.path.exists(target_path)}")
    
    if not os.path.exists(target_path):
        try:
            available_folders = []
            base_exists = os.path.exists(BASE_TARGET_PATH)
            
            if base_exists:
                all_items = os.listdir(BASE_TARGET_PATH)
                for item in all_items:
                    item_path = os.path.join(BASE_TARGET_PATH, item)
                    if os.path.isdir(item_path):
                        available_folders.append(item)
                        # List subdirectories
                        try:
                            sub_items = os.listdir(item_path)
                            print(f"📁 {item}/ contains: {sub_items[:5]}")  # Show first 5
                        except:
                            pass
            
            error_msg = f"Target folder not found: {target_path}. BASE_TARGET_PATH: {BASE_TARGET_PATH}. BASE exists: {base_exists}. All items: {all_items if base_exists else 'N/A'}. Available folders: {available_folders}"
        except Exception as e:
            error_msg = f"Target folder not found: {target_path}. BASE_TARGET_PATH: {BASE_TARGET_PATH}. Error: {str(e)}"
        
        raise HTTPException(status_code=404, detail=error_msg)
    
    all_data = process_logs_and_generate_json(target_path)
    return JSONResponse(all_data)