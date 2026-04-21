import json
import re

# Load the scraped dashboard
with open("cred_dump/router_dashboard.json", "r") as f:
    raw_data = json.load(f)

parsed_data = {}

# === Parse Home ===
parsed_data['Home'] = {
    "Client Efficiency": {
        "Good": re.search(r"Good\s+(\d+)", raw_data["Home"]),
        "Fair": re.search(r"Fair\s+(\d+)", raw_data["Home"]),
        "Poor": re.search(r"Poor\s+(\d+)", raw_data["Home"]),
        "Total": re.search(r"Total\s+(\d+)", raw_data["Home"])
    }
}

# Extract values or None
for key in parsed_data['Home']["Client Efficiency"]:
    match = parsed_data['Home']["Client Efficiency"][key]
    parsed_data['Home']["Client Efficiency"][key] = match.group(1) if match else None

# === Parse Connection Info ===
parsed_data["Connection"] = {
    "WAN MAC": re.search(r"WAN MAC Address\s+([a-fA-F0-9:]+)", raw_data["Connection"]).group(1),
    "ISP Protocol": re.search(r"ISP Protocol\s+(\w+)", raw_data["Connection"]).group(1),
    "WiFi Radios": re.search(r"WiFi Radios\s+([^\n]+)", raw_data["Connection"]).group(1)
}

# === Parse Devices Table ===
device_matches = re.findall(
    r"([^\s]+)\(([\d:]+)\)\s+([\d\.]+)\s+([\d:]+)\s+(Active|Inactive)",
    raw_data["Devices"]
)
parsed_data["Devices"] = [
    {
        "Name": match[0],
        "MAC": match[1],
        "IP": match[2],
        "MAC_Repeat": match[3],
        "Status": match[4]
    } for match in device_matches
]

# === Parse Internet Settings ===
parsed_data["Internet"] = {
    "IPv4 Protocol": re.search(r"IPv4 WAN Protocol\s+(\w+)", raw_data["Internet"]).group(1),
    "IPv6 Protocol": re.search(r"IPv6 WAN Protocol\s+(\w+)", raw_data["Internet"]).group(1),
    "IPv4 Connection": re.search(r"IPv4 Connection\s+([^\n]+)", raw_data["Internet"]).group(1),
    "IPv6 Connection": re.search(r"IPv6 Connection\s+([^\n]+)", raw_data["Internet"]).group(1)
}

# === Parse Ethernet Ports ===
eth_matches = re.findall(r"(\d)\s+(\w+)\s+(\d+)\s+(\d+)", raw_data["Ethernet"])
parsed_data["Ethernet"] = [
    {
        "Port": match[0],
        "Speed": match[1],
        "Packets Sent": match[2],
        "Packets Received": match[3]
    } for match in eth_matches
]

# === Parse Wi-Fi ===
parsed_data["Wi-Fi"] = {
    "SSID": re.search(r"Network Name \(SSID\):\s+([^\s]+)", raw_data["Wi-Fi"]).group(1),
    "SSID State": re.search(r"SSID State\s+(\w+)", raw_data["Wi-Fi"]).group(1),
    "Visibility": re.search(r"SSID Visibility\s+(\w+)", raw_data["Wi-Fi"]).group(1),
    "Security": re.search(r"Wireless Security Type\s+([^\n]+)", raw_data["Wi-Fi"]).group(1),
    "Mode": re.search(r"Wireless Mode\s+([^\n]+)", raw_data["Wi-Fi"]).group(1),
    "Frequency": re.search(r"Frequency\s+([^\n]+)", raw_data["Wi-Fi"]).group(1),
    "Channel": re.search(r"Operating Channel\s+([^\n]+)", raw_data["Wi-Fi"]).group(1)
}

# === Save parsed output ===
with open("cred_dump/router_parsed_data.json", "w") as f:
    json.dump(parsed_data, f, indent=2)

print("✅ Parsed structured data saved to 'router_parsed_data.json'")
