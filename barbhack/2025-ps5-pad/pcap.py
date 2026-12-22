import pyshark

# Load the pcap file
pcap_file = "wireless_shark.pcap"
cap = pyshark.FileCapture(pcap_file, display_filter="l2cap")

# Extract only the L2CAP payloads
l2cap_payloads = []

for pkt in cap:
    try:
        if "L2CAP" in pkt:
            # Extract raw payload if available
            if hasattr(pkt.l2cap, "payload"):
                l2cap_payloads.append(pkt.l2cap.payload.binary_value)
    except Exception:
        continue

cap.close()

# Save payloads in hex for inspection
hex_payloads = [p.hex() for p in l2cap_payloads]

import pandas as pd
df = pd.DataFrame(hex_payloads, columns=["L2CAP Payload (hex)"])

import caas_jupyter_tools
caas_jupyter_tools.display_dataframe_to_user("L2CAP Payloads", df)

