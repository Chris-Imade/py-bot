#!/usr/bin/env python3
"""
Quick installation test script for Gold Trading Bot
Tests core functionality without requiring MT5 or advanced packages.
"""

import sys
import importlib
from typing import List, Tuple

def test_import(module_name: str, package_name: str = None) -> Tuple[bool, str]:
    """Test if a module can be imported."""
    try:
        if package_name:
            importlib.import_module(module_name, package_name)
        else:
            importlib.import_module(module_name)
        return True, f"✅ {module_name}"
    except ImportError as e:
        return False, f"❌ {module_name}: {str(e)}"

def test_core_functionality():
    """Test core trading bot functionality."""
    print("🧪 Testing Core Functionality...")
    
    try:
        # Test data loading
        from core.data_loader import DataLoader
        data_loader = DataLoader()
        print("✅ DataLoader imported successfully")
        
        # Test strategy loading
        from strategies import list_strategies, get_strategy
        strategies = list_strategies()
        print(f"✅ Found {len(strategies)} trading strategies")
        
        # Test analytics
        from core.analytics import TradingAnalytics
        analytics = TradingAnalytics()
        print("✅ TradingAnalytics imported successfully")
        
        # Test backtest engine
        from core.backtest import BacktestEngine
        print("✅ BacktestEngine imported successfully")
        
        return True
    except Exception as e:
        print(f"❌ Core functionality test failed: {e}")
        return False

def main():
    """Main test function."""
    print("🚀 Gold Trading Bot - Installation Test")
    print("=" * 50)
    
    # Test Python version
    python_version = sys.version_info
    print(f"🐍 Python version: {python_version.major}.{python_version.minor}.{python_version.micro}")
    
    if python_version.major != 3 or python_version.minor != 10:
        print("⚠️  Warning: Recommended Python version is 3.10.x")
    
    print("\n📦 Testing Package Imports...")
    
    # Core packages
    core_packages = [
        ("pandas", None),
        ("numpy", None),
        ("yfinance", None),
        ("yaml", "PyYAML"),
        ("requests", None),
        ("streamlit", None),
        ("plotly", None),
        ("scipy", None),
    ]
    
    # Optional packages
    optional_packages = [
        ("sklearn", "scikit-learn"),
        ("MetaTrader5", "MetaTrader5"),
        ("talib", "TA-Lib"),
        ("ta", "ta"),
    ]
    
    # Test core packages
    core_results = []
    for module, package in core_packages:
        success, message = test_import(module, package)
        core_results.append(success)
        print(f"  {message}")
    
    print(f"\n📊 Core Packages: {sum(core_results)}/{len(core_results)} successful")
    
    # Test optional packages
    print("\n🔧 Testing Optional Packages...")
    optional_results = []
    for module, package in optional_packages:
        success, message = test_import(module, package)
        optional_results.append(success)
        print(f"  {message}")
    
    print(f"\n📊 Optional Packages: {sum(optional_results)}/{len(optional_results)} successful")
    
    # Test core functionality
    print("\n" + "=" * 50)
    core_functional = test_core_functionality()
    
    # Final summary
    print("\n" + "=" * 50)
    print("📋 INSTALLATION TEST SUMMARY")
    print("=" * 50)
    
    core_success_rate = sum(core_results) / len(core_results) * 100
    print(f"Core Packages: {core_success_rate:.1f}% ({sum(core_results)}/{len(core_results)})")
    
    optional_success_rate = sum(optional_results) / len(optional_results) * 100
    print(f"Optional Packages: {optional_success_rate:.1f}% ({sum(optional_results)}/{len(optional_results)})")
    
    print(f"Core Functionality: {'✅ PASS' if core_functional else '❌ FAIL'}")
    
    # Recommendations
    print("\n🎯 RECOMMENDATIONS:")
    
    if core_success_rate >= 80 and core_functional:
        print("✅ Ready to test dashboard: streamlit run dashboard/app.py")
        print("✅ Ready to run backtests: python main.py backtest --help")
    else:
        print("❌ Core installation incomplete. Please install missing packages.")
    
    if sum(optional_results) == 0:
        print("💡 Consider installing optional packages for full functionality")
    
    if not any(test_import(pkg, None)[0] for pkg in ["MetaTrader5"]):
        print("💡 For live trading, install MT5 desktop app and MetaTrader5 package")
    
    print("\n🚀 Happy Trading! 📈")
    
    return core_success_rate >= 80 and core_functional

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
