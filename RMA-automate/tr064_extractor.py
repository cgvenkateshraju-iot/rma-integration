import requests

def tr064_get_info(ip="192.168.1.1"):
    """
    Attempt to query TR-064 SOAP API for basic router info.
    Only works if router exposes port 49000 and supports TR-064.
    """
    try:
        url = f"http://{ip}:49000/upnp/control/deviceinfo"
        headers = {
            "SOAPACTION": "\"urn:dslforum-org:service:DeviceInfo:1#GetInfo\"",
            "Content-Type": "text/xml; charset=\"utf-8\""
        }

        body = """<?xml version="1.0"?>
        <s:Envelope
            xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
            s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
          <s:Body>
            <u:GetInfo xmlns:u="urn:dslforum-org:service:DeviceInfo:1" />
          </s:Body>
        </s:Envelope>"""

        res = requests.post(url, headers=headers, data=body, timeout=5)
        if res.status_code == 200:
            print("✅ TR-064 Response received")
            return res.text
        else:
            print(f"⚠️ TR-064 returned status {res.status_code}")
            return None

    except Exception as e:
        print(f"❌ TR-064 error: {e}")
        return None
