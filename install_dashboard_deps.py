#!/usr/bin/env python3
"""
Install Dashboard Dependencies
Installs only the essential packages needed for the dashboard
"""

import subprocess
import sys
import os

def run_command(cmd):
    """Run command and return success status"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✅ Success: {cmd}")
            return True
        else:
            print(f"❌ Failed: {cmd}")
            print(f"Error: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ Exception: {str(e)}")
        return False

def main():
    print("🔧 Installing Dashboard Dependencies")
    print("=" * 40)
    
    # Activate venv and install packages one by one
    base_cmd = "source venv/bin/activate && "
    
    # Essential packages (avoid problematic ones)
    packages = [
        "streamlit==1.28.0 --no-deps",
        "plotly==5.17.0",
        "altair<5",  # Avoid newer versions that require pyarrow
        "click>=7.0",
        "importlib-metadata",
        "packaging",
        "pillow",
        "protobuf<4",
        "rich",
        "toml",
        "tornado>=6.0.3,<7",
        "tzlocal",
        "validators",
        "watchdog",
        "gitpython",
        "pydeck<1",
        "blinker",
        "cachetools",
        "tenacity"
    ]
    
    success_count = 0
    
    for package in packages:
        cmd = f"{base_cmd}pip install {package}"
        if run_command(cmd):
            success_count += 1
        else:
            print(f"⚠️ Skipping {package}")
    
    print(f"\n📊 Results: {success_count}/{len(packages)} packages installed")
    
    # Test streamlit import
    test_cmd = f"{base_cmd}python -c 'import streamlit; print(\"Streamlit version:\", streamlit.__version__)'"
    if run_command(test_cmd):
        print("\n🎉 Streamlit is ready!")
        print("\nYou can now run:")
        print("source venv/bin/activate && python3 main.py dashboard-live")
    else:
        print("\n⚠️ Streamlit test failed, but simple dashboard is available:")
        print("source venv/bin/activate && python3 simple_dashboard.py")

if __name__ == "__main__":
    main()
