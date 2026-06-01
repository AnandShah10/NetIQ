#!/usr/bin/env python3
"""
Desktop launcher using pywebview.
This starts the backend FastAPI server in a daemon thread,
then pops up a native OS window displaying the dashboard.
"""

import sys
import os
import threading
import time
import urllib.request
import webview

# Ensure project root is on Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.main import main as start_backend
from backend import config

def wait_for_server():
    """Wait until the FastAPI server is responsive."""
    url = f"http://{config.API_HOST}:{config.API_PORT}/api/status"
    for _ in range(30):
        try:
            urllib.request.urlopen(url, timeout=1)
            return True
        except Exception:
            time.sleep(0.5)
    return False

if __name__ == "__main__":
    # 1. Start the FastAPI backend and data collector in a background thread
    server_thread = threading.Thread(target=start_backend, daemon=True)
    server_thread.start()

    # 2. Wait for it to become ready
    print("Waiting for local server to start...")
    if not wait_for_server():
        print("Error: Server failed to start.")
        sys.exit(1)

    # 3. Launch native desktop window pointing to the React frontend
    url = f"http://{config.API_HOST}:{config.API_PORT}/"
    print(f"Opening desktop window targeting: {url}")
    
    webview.create_window(
        "NetIQ - Internet Usage Tracker",
        url,
        width=1200,
        height=800,
        min_size=(900, 600),
        background_color="#0f172a" # Matches the premium dark mode slate
    )
    
    # Blocks until the window is closed by the user
    webview.start()
    print("Window closed. Exiting...")
