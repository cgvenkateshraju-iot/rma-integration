import sys
import os
import re
import json

def parse_free_block(log):
  
    mem_match = re.search(r'Mem:\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)', log)
    swap_match = re.search(r'Swap:\s+(\d+)\s+(\d+)\s+(\d+)', log)

    result = {}
    if mem_match:
        result['memory_total_kB'] = int(mem_match.group(1))
        result['memory_used_kB'] = int(mem_match.group(2))
        result['memory_free_kB'] = int(mem_match.group(3))
        result['memory_shared_kB'] = int(mem_match.group(4))
        result['memory_buff_cache_kB'] = int(mem_match.group(5))
    if swap_match:
        result['swap_total_kB'] = int(swap_match.group(1))
        result['swap_used_kB'] = int(swap_match.group(2))
        result['swap_free_kB'] = int(swap_match.group(3))
    return result

def main(input_folder, output_folder):
    sysstatus_path = os.path.join(input_folder, 'sysstatus.txt')

    if not os.path.exists(sysstatus_path):
        print(f"❌ {sysstatus_path} not found")
        return

    with open(sysstatus_path, 'r') as file:
        log_data = file.read()

    summary = {
        'memory': parse_free_block(log_data)
    }

    os.makedirs(output_folder, exist_ok=True)
    output_path = os.path.join(output_folder, 'system_summary.json')
    with open(output_path, 'w') as out_file:
        json.dump(summary, out_file, indent=4)

    print(f"✅ system_summary.json saved to {output_path}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python mem_process.py <input_folder> <output_folder>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
