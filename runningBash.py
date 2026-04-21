import subprocess
import json
import re

def run_usb_check_script():
    result = subprocess.run(
        ["bash", "check_usb_connected.sh"],
        capture_output=True,
        text=True
    )

    stdout = result.stdout.strip()
    stderr = result.stderr.strip()

    print("STDERR:", stderr)

    # Extract only the JSON block using regex
    match = re.search(r'\{[\s\S]*\}', stdout)
    if not match:
        print("No JSON found in output!")
        print(stdout)
        return None

    json_text = match.group(0).strip()

    # Try to load JSON now
    try:
        return json.loads(json_text)
    except json.JSONDecodeError as e:
        print("JSON decode error:", e)
        print("Extracted JSON:")
        print(json_text)
        return None


# Run and print result
json_result = run_usb_check_script()
print("\nFinal Parsed JSON:")
print(json_result)
