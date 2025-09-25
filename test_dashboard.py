#!/usr/bin/env python3
"""
Test Dashboard Dependencies
"""

def test_imports():
    print("Testing dashboard dependencies...")
    
    try:
        import streamlit
        print("✅ Streamlit imported successfully")
    except ImportError as e:
        print(f"❌ Streamlit import failed: {e}")
        return False
    
    try:
        import plotly
        print("✅ Plotly imported successfully")
    except ImportError as e:
        print(f"❌ Plotly import failed: {e}")
        return False
    
    try:
        import pandas
        print("✅ Pandas imported successfully")
    except ImportError as e:
        print(f"❌ Pandas import failed: {e}")
        return False
    
    try:
        import numpy
        print("✅ Numpy imported successfully")
    except ImportError as e:
        print(f"❌ Numpy import failed: {e}")
        return False
    
    print("\n🎉 All dashboard dependencies are working!")
    return True

if __name__ == "__main__":
    test_imports()
