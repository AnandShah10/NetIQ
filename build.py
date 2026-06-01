import os
import subprocess
import sys

def main():
    print("=== NetIQ Build Automation ===")
    
    # 1. Build the React frontend
    frontend_dir = os.path.join(os.path.dirname(__file__), "frontend")
    print("\n[1/3] Building React frontend...")
    # Use shell=True for npm on Windows
    result = subprocess.run(["npm", "run", "build"], cwd=frontend_dir, shell=True)
    if result.returncode != 0:
        print("Frontend build failed.")
        sys.exit(1)
        
    # 2. Check if PyInstaller is installed
    print("\n[2/3] Checking PyInstaller...")
    try:
        import PyInstaller.__main__
    except ImportError:
        print("PyInstaller not found. Please install with 'pip install pyinstaller'.")
        sys.exit(1)

    # 3. Run PyInstaller
    print("\n[3/3] Packaging executable with PyInstaller...")
    # --noconfirm: overwrite existing build without asking
    # --onefile: create a single executable
    # --noconsole: don't show the command prompt when running
    # --add-data: embed the compiled frontend folder
    # --hidden-import: Ensure uvicorn workers and sqlite3 are bundled
    
    separator = ";" if os.name == 'nt' else ":"
    frontend_data = f"frontend/dist{separator}frontend/dist"

    args = [
        "desktop.py",
        "--name", "NetIQ",
        "--noconfirm",
        "--onefile",
        "--noconsole",
        "--add-data", frontend_data,
        "--hidden-import", "uvicorn",
        "--hidden-import", "sqlite3",
        "--hidden-import", "webview",
        "--hidden-import", "psutil",
        "--hidden-import", "fastapi",
        "--clean"
    ]
    
    PyInstaller.__main__.run(args)
    print("\n=== Build Complete ===")
    print("Executable generated in: dist/NetIQ.exe")

if __name__ == "__main__":
    main()
