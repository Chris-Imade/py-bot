#!/bin/bash

# ============================================================================
# Gold Trading Bot - Installation Script for macOS
# ============================================================================
# This script handles the installation of dependencies in the correct order
# to avoid common issues with PyArrow and other problematic packages.
# ============================================================================

set -e  # Exit on any error

echo "🚀 Gold Trading Bot - Installation Script"
echo "=========================================="

# Check if we're in a virtual environment
if [[ "$VIRTUAL_ENV" == "" ]]; then
    echo "❌ Error: Please activate your virtual environment first!"
    echo "   Run: source venv/bin/activate"
    exit 1
fi

echo "✅ Virtual environment detected: $VIRTUAL_ENV"

# Check Python version
PYTHON_VERSION=$(python --version 2>&1 | awk '{print $2}')
echo "🐍 Python version: $PYTHON_VERSION"

if [[ ! "$PYTHON_VERSION" =~ ^3\.10\. ]]; then
    echo "⚠️  Warning: This script is optimized for Python 3.10.x"
    echo "   Your version: $PYTHON_VERSION"
    read -p "   Continue anyway? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Function to install packages with retry
install_with_retry() {
    local package=$1
    local max_attempts=3
    local attempt=1
    
    while [ $attempt -le $max_attempts ]; do
        echo "📦 Installing $package (attempt $attempt/$max_attempts)..."
        if pip install "$package"; then
            echo "✅ Successfully installed $package"
            return 0
        else
            echo "❌ Failed to install $package (attempt $attempt)"
            attempt=$((attempt + 1))
            if [ $attempt -le $max_attempts ]; then
                echo "🔄 Retrying in 3 seconds..."
                sleep 3
            fi
        fi
    done
    
    echo "💥 Failed to install $package after $max_attempts attempts"
    return 1
}

# Step 1: Upgrade pip and essential tools
echo ""
echo "📋 Step 1: Upgrading pip and essential tools..."
pip install --upgrade pip setuptools wheel

# Step 2: Install minimal requirements first
echo ""
echo "📋 Step 2: Installing minimal requirements for dashboard testing..."
if [ -f "requirements-minimal.txt" ]; then
    pip install -r requirements-minimal.txt
    echo "✅ Minimal requirements installed successfully!"
else
    echo "❌ requirements-minimal.txt not found!"
    exit 1
fi

# Step 3: Test dashboard functionality
echo ""
echo "📋 Step 3: Testing dashboard functionality..."
echo "🧪 Running a quick import test..."

python -c "
try:
    import streamlit
    import plotly
    import pandas
    import numpy
    import yfinance
    print('✅ All core packages imported successfully!')
except ImportError as e:
    print(f'❌ Import error: {e}')
    exit(1)
"

if [ $? -eq 0 ]; then
    echo "✅ Dashboard dependencies are working!"
else
    echo "❌ Dashboard test failed!"
    exit 1
fi

# Step 4: Optional - Install additional packages
echo ""
echo "📋 Step 4: Optional additional packages..."
read -p "🤔 Install scikit-learn for ML features? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    install_with_retry "scikit-learn>=1.3.0,<1.5.0"
fi

# Step 5: MetaTrader5 installation
echo ""
echo "📋 Step 5: MetaTrader5 integration..."
echo "⚠️  MetaTrader5 requires the MT5 desktop application to be installed first!"
echo "   Download from: https://www.metatrader5.com/en/download"
echo ""
read -p "🤔 Have you installed MT5 desktop app and want to install MetaTrader5 package? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    install_with_retry "MetaTrader5>=5.0.45"
fi

# Step 6: Advanced packages (optional)
echo ""
echo "📋 Step 6: Advanced packages (optional)..."
read -p "🤔 Install advanced technical analysis libraries? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "📦 Installing technical analysis libraries..."
    
    # Try to install TA-Lib (might require system dependencies)
    echo "🔧 Attempting to install TA-Lib..."
    if command -v brew >/dev/null 2>&1; then
        echo "🍺 Homebrew detected, installing ta-lib system dependency..."
        brew install ta-lib || echo "⚠️  Failed to install ta-lib via brew, continuing..."
    fi
    
    install_with_retry "TA-Lib>=0.4.25" || echo "⚠️  TA-Lib installation failed, skipping..."
    install_with_retry "ta>=0.10.2" || echo "⚠️  ta installation failed, skipping..."
    install_with_retry "pandas-ta>=0.3.14b" || echo "⚠️  pandas-ta installation failed, skipping..."
fi

# Final summary
echo ""
echo "🎉 Installation Summary"
echo "======================"
echo "✅ Core dependencies: Installed"
echo "✅ Dashboard components: Installed"
echo "✅ Basic functionality: Tested"
echo ""
echo "🚀 Next Steps:"
echo "1. Test the dashboard: streamlit run dashboard/app.py"
echo "2. If MT5 is installed, uncomment MetaTrader5 in requirements.txt"
echo "3. For additional features, install packages from requirements.txt as needed"
echo ""
echo "📚 Documentation:"
echo "- Main CLI: python main.py --help"
echo "- Dashboard: streamlit run dashboard/app.py"
echo "- Configuration: Edit config/trading_config.yaml"
echo ""
echo "🎯 Happy Trading! 📈"
