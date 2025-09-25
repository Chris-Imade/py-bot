#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Simple MetaAPI Installation Check
"""

import sys
import os

def main():
    print("MetaAPI Installation Check")
    print("=" * 30)
    
    # Check Python version
    print("Python version: {}.{}.{}".format(sys.version_info.major, sys.version_info.minor, sys.version_info.micro))
    
    # Check MetaAPI SDK
    try:
        import metaapi_cloud_sdk
        print("SUCCESS: MetaAPI SDK installed")
    except ImportError:
        print("ERROR: MetaAPI SDK not installed")
        print("Run: pip install metaapi-cloud-sdk")
        return False
    
    # Check dotenv
    try:
        import dotenv
        print("SUCCESS: python-dotenv installed")
    except ImportError:
        print("ERROR: python-dotenv not installed")
        print("Run: pip install python-dotenv")
        return False
    
    # Check .env file
    if os.path.exists('.env'):
        print("SUCCESS: .env file exists")
        
        # Load and check variables
        from dotenv import load_dotenv
        load_dotenv()
        
        token = os.getenv('METAAPI_TOKEN')
        account_id = os.getenv('METAAPI_ACCOUNT_ID')
        
        if token and len(token) > 20:
            print("SUCCESS: METAAPI_TOKEN found")
        else:
            print("ERROR: METAAPI_TOKEN missing or invalid")
        
        if account_id and account_id != 'your_account_id':
            print("SUCCESS: METAAPI_ACCOUNT_ID configured")
        else:
            print("ERROR: METAAPI_ACCOUNT_ID not configured")
            print("Add your account ID from https://app.metaapi.cloud/")
    else:
        print("ERROR: .env file missing")
        print("Run: cp .env.template .env")
    
    print("\nNext steps:")
    print("1. Configure .env file with your MetaAPI credentials")
    print("2. Run: python test_metaapi.py")
    
    return True

if __name__ == "__main__":
    main()
