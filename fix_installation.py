#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Installation Fix Script
Diagnoses and fixes common installation issues
"""

import sys
import subprocess
import importlib
import os

def check_python_version():
    """Check Python version compatibility"""
    print(f"Python version: {sys.version}")
    
    if sys.version_info < (3, 8):
        print("ERROR: Python 3.8+ required for MetaAPI")
        return False
    elif sys.version_info >= (3, 12):
        print("WARNING: Python 3.12+ detected - some packages may have compatibility issues")
    
    return True

def check_package(package_name, import_name=None):
    """Check if a package is installed and importable"""
    if import_name is None:
        import_name = package_name.replace('-', '_')
    
    try:
        importlib.import_module(import_name)
        print(f"✅ {package_name} - OK")
        return True
    except ImportError:
        print(f"❌ {package_name} - Missing")
        return False

def install_package(package):
    """Install a single package"""
    try:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', package])
        return True
    except subprocess.CalledProcessError:
        return False

def main():
    """Main diagnostic function"""
    print("🔧 MetaAPI Installation Diagnostics")
    print("=" * 40)
    
    # Check Python version
    if not check_python_version():
        sys.exit(1)
    
    print("\n📦 Checking core packages...")
    
    # Core packages to check
    packages = [
        ('python-dotenv', 'dotenv'),
        ('pandas', 'pandas'),
        ('numpy', 'numpy'),
        ('asyncio', 'asyncio'),
        ('metaapi-cloud-sdk', 'metaapi_cloud_sdk'),
        ('streamlit', 'streamlit'),
        ('plotly', 'plotly'),
    ]
    
    missing_packages = []
    
    for package, import_name in packages:
        if not check_package(package, import_name):
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n⚠️  Found {len(missing_packages)} missing packages")
        print("🔄 Attempting to install missing packages...")
        
        for package in missing_packages:
            print(f"Installing {package}...")
            if install_package(package):
                print(f"✅ {package} installed successfully")
            else:
                print(f"❌ Failed to install {package}")
    
    print("\n🧪 Testing MetaAPI import...")
    try:
        from metaapi_cloud_sdk import MetaApi
        print("✅ MetaAPI SDK import successful")
    except ImportError as e:
        print(f"❌ MetaAPI SDK import failed: {e}")
        print("🔧 Try: pip install metaapi-cloud-sdk")
    
    print("\n📁 Checking environment setup...")
    
    # Check .env file
    if os.path.exists('.env'):
        print("✅ .env file exists")
        
        # Check for required variables
        from dotenv import load_dotenv
        load_dotenv()
        
        token = os.getenv('METAAPI_TOKEN')
        account_id = os.getenv('METAAPI_ACCOUNT_ID')
        
        if token and len(token) > 20:
            print("✅ METAAPI_TOKEN found")
        else:
            print("❌ METAAPI_TOKEN missing or invalid")
        
        if account_id and account_id != 'your_account_id':
            print("✅ METAAPI_ACCOUNT_ID configured")
        else:
            print("❌ METAAPI_ACCOUNT_ID not configured")
            print("💡 Add your account ID from https://app.metaapi.cloud/")
    else:
        print("❌ .env file missing")
        print("🔧 Run: cp .env.template .env")
    
    print("\n🎯 Next Steps:")
    if missing_packages:
        print("1. Fix missing packages above")
    print("2. Configure .env file with your MetaAPI credentials")
    print("3. Run: python test_metaapi.py")
    print("4. Run: python main.py dashboard-live")

if __name__ == "__main__":
    main()
