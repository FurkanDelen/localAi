# integration/network_info.py
# Utility to display local network information for Android connection setup.
# Shows the PC's LAN IP address that the Android app should connect to.

import socket
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import SERVER_PORT, INTEGRATION_MODE, API_KEY


def get_local_ip() -> str:
    """Get the PC's local network IP address (not 127.0.0.1)."""
    try:
        # Connect to a public IP without actually sending data
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "Unable to determine"


def print_connection_info():
    """Print connection instructions for Android app setup."""
    local_ip = get_local_ip()
    base_url = f"http://{local_ip}:{SERVER_PORT}"

    print("=" * 55)
    print("LinguaForge Android Connection Info")
    print("=" * 55)
    print(f"Integration mode : {INTEGRATION_MODE}")
    print(f"PC local IP      : {local_ip}")
    print(f"Server port      : {SERVER_PORT}")
    print(f"Android base URL : {base_url}")
    print(f"API key set      : {'YES' if API_KEY else 'NO (required for LAN mode)'}")
    print()

    if INTEGRATION_MODE == "local":
        print("WARNING: Server is in local-only mode (127.0.0.1).")
        print("Android cannot connect in this mode.")
        print()
        print("To enable LAN access:")
        print("  1. Open .env file")
        print("  2. Set: INTEGRATION_MODE=lan")
        print("  3. Set: AI_SERVER_HOST=0.0.0.0")
        print("  4. Set: AI_API_KEY=<your strong random key>")
        print("  5. Restart the server")
    else:
        print("Server is in LAN mode.")
        print()
        print("In LinguaForge Android app, configure:")
        print(f"  Base URL : {base_url}")
        print(f"  API Key  : {'[set in .env]' if API_KEY else '[NOT SET - REQUIRED]'}")
        print()
        print("Test connection from Android:")
        print(f"  GET {base_url}/health")
        print()
        print("SECURITY REMINDER:")
        print("  - Only connect on trusted home/private WiFi")
        print("  - Never expose this server to public internet")
        print("  - The API key protects against unauthorized access on your LAN")

    print("=" * 55)


def get_connection_info_dict() -> dict:
    """Return connection info as dict for the /integration/info endpoint."""
    local_ip = get_local_ip()
    return {
        "integration_mode": INTEGRATION_MODE,
        "local_ip": local_ip,
        "server_port": SERVER_PORT,
        "android_base_url": f"http://{local_ip}:{SERVER_PORT}",
        "api_key_configured": bool(API_KEY),
        "lan_ready": INTEGRATION_MODE == "lan" and bool(API_KEY),
        "instructions": {
            "step1": "Enable LAN mode: set INTEGRATION_MODE=lan in .env",
            "step2": "Generate API key: python -c \"import secrets; print(secrets.token_hex(32))\"",
            "step3": f"Set AI_API_KEY=<key> and AI_SERVER_HOST=0.0.0.0 in .env",
            "step4": "Restart server with new settings",
            "step5": f"In LinguaForge, set base URL to http://{local_ip}:{SERVER_PORT}",
        }
    }


if __name__ == "__main__":
    print_connection_info()