#!/usr/bin/env python3
"""
MetaAPI Installation Script
Handles installation of MetaAPI dependencies with error handling
"""

import subprocess
import sys
import os

def run_pip_install(packages):
    """Run pip install with error handling"""
    try:
        cmd = [sys.executable, '-m', 'pip', 'install'] + packages
        print(f"Installing: {' '.join(packages)}")
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✅ Installation successful!")
            return True
        else:
            print(f"❌ Installation failed:")
            print(result.stderr)
            return False
    except Exception as e:
        print(f"❌ Installation error: {str(e)}")
        return False

def main():
    """Main installation function"""
    print("🚀 Installing MetaAPI Trading Bot Dependencies")
    print("=" * 50)
    
    # Essential packages for MetaAPI
    essential_packages = [
        'metaapi-cloud-sdk>=29.0.0',
        'python-dotenv',
        'asyncio'
    ]
    
    # Data processing packages
    data_packages = [
        'pandas>=1.3.0',
        'numpy>=1.21.0'
    ]
    
    # Web interface packages
    web_packages = [
        'streamlit>=1.28.0',
        'plotly>=5.0.0',
        'streamlit-plotly-events'
    ]
    
    # Financial data packages
    finance_packages = [
        'yfinance>=0.2.0'
    ]
    
    # Install in stages
    stages = [
        ("Essential MetaAPI packages", essential_packages),
        ("Data processing packages", data_packages),
        ("Web interface packages", web_packages),
        ("Financial data packages", finance_packages)
    ]
    
    failed_packages = []
    
    for stage_name, packages in stages:
        print(f"\n📦 Installing {stage_name}...")
        
        for package in packages:
            if not run_pip_install([package]):
                failed_packages.append(package)
                print(f"⚠️  Failed to install {package}, continuing...")
    
    print("\n" + "=" * 50)
    print("📋 Installation Summary")
    print("=" * 50)
    
    if not failed_packages:
        print("✅ All packages installed successfully!")
        print("\n🎉 MetaAPI integration is ready!")
        print("\nNext steps:")
        print("1. Add your MetaAPI Account ID to .env file")
        print("2. Run: python test_metaapi.py")
        print("3. Run: python main.py dashboard-live")
    else:
        print(f"⚠️  {len(failed_packages)} packages failed to install:")
        for package in failed_packages:
            print(f"   - {package}")
        
        print("\n🔧 Manual installation:")
        print("Try installing failed packages individually:")
        for package in failed_packages:
            print(f"   pip install {package}")
    
    print("\n📚 For help, see: METAAPI_SETUP.md")

if __name__ == "__main__":
    main()
