#!/usr/bin/env python3
"""
Simple MetaAPI Trading Dashboard
Lightweight version without heavy dependencies
"""

import os
import sys
import asyncio
from datetime import datetime
from dotenv import load_dotenv

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Load environment variables
load_dotenv()

def print_banner():
    print("=" * 60)
    print("🤖 MetaAPI Trading Bot - Simple Dashboard")
    print("=" * 60)

def show_config():
    print("\n📊 Current Configuration:")
    print("-" * 30)
    
    # Check MetaAPI credentials
    token = os.getenv('METAAPI_TOKEN')
    account_id = os.getenv('METAAPI_ACCOUNT_ID')
    
    if token:
        print(f"✅ MetaAPI Token: {token[:20]}...")
    else:
        print("❌ MetaAPI Token: Not configured")
    
    if account_id and account_id != 'your_account_id':
        print(f"✅ Account ID: {account_id}")
    else:
        print("❌ Account ID: Not configured")
        print("   💡 Add your account ID from https://app.metaapi.cloud/")

def show_menu():
    print("\n🎮 Available Commands:")
    print("-" * 30)
    print("1. Test MetaAPI Connection")
    print("2. Start Trading (ICC Strategy)")
    print("3. Start Trading (EMA Breakout)")
    print("4. Start Trading (Gold Scalper)")
    print("5. Start Trading (Trend Following)")
    print("6. View Account Info")
    print("7. Launch Full Dashboard (if Streamlit available)")
    print("0. Exit")

async def test_connection():
    print("\n🔌 Testing MetaAPI Connection...")
    
    try:
        from core.metaapi_manager import MetaAPIManager
        
        token = os.getenv('METAAPI_TOKEN')
        account_id = os.getenv('METAAPI_ACCOUNT_ID')
        
        if not token or not account_id or account_id == 'your_account_id':
            print("❌ MetaAPI credentials not configured")
            return False
        
        metaapi = MetaAPIManager(token, account_id)
        
        print("⏳ Connecting...")
        connected = await metaapi.connect()
        
        if connected:
            print("✅ Connection successful!")
            
            # Get account info
            account_info = await metaapi.get_account_info()
            print(f"   Account: {account_info.get('name', 'N/A')}")
            print(f"   Balance: {account_info.get('balance', 0):.2f} {account_info.get('currency', 'USD')}")
            print(f"   Type: {account_info.get('account_type', 'N/A')}")
            
            await metaapi.disconnect()
            return True
        else:
            print("❌ Connection failed")
            return False
            
    except Exception as e:
        print(f"❌ Connection error: {str(e)}")
        return False

def start_trading(strategy_name):
    print(f"\n🚀 Starting {strategy_name} Trading...")
    print("Configuration:")
    print("  Symbol: XAUUSD")
    print("  Timeframe: 5m")
    print("  Position Size: 0.01")
    print("  Max Positions: 3")
    
    # Use the command line version
    cmd = f"python3 main.py metaapi --strategy \"{strategy_name}\" --symbol XAUUSD --timeframe 5m --position-size 0.01"
    print(f"\nExecuting: {cmd}")
    
    import subprocess
    try:
        # Activate venv and run command
        full_cmd = f"source venv/bin/activate && {cmd}"
        subprocess.run(full_cmd, shell=True, cwd=os.getcwd())
    except KeyboardInterrupt:
        print("\n⏹️ Trading stopped by user")
    except Exception as e:
        print(f"❌ Trading error: {str(e)}")

def launch_full_dashboard():
    print("\n🌐 Launching Full Dashboard...")
    
    try:
        import subprocess
        cmd = "source venv/bin/activate && python3 main.py dashboard-live"
        subprocess.run(cmd, shell=True, cwd=os.getcwd())
    except Exception as e:
        print(f"❌ Dashboard launch failed: {str(e)}")
        print("💡 Try installing missing dependencies:")
        print("   source venv/bin/activate && pip install streamlit plotly")

async def main():
    print_banner()
    show_config()
    
    while True:
        show_menu()
        
        try:
            choice = input("\n👉 Enter your choice (0-7): ").strip()
            
            if choice == '0':
                print("👋 Goodbye!")
                break
            elif choice == '1':
                await test_connection()
            elif choice == '2':
                start_trading("ICC Strategy")
            elif choice == '3':
                start_trading("EMA Breakout")
            elif choice == '4':
                start_trading("Gold Scalper")
            elif choice == '5':
                start_trading("Trend Following")
            elif choice == '6':
                await test_connection()
            elif choice == '7':
                launch_full_dashboard()
            else:
                print("❌ Invalid choice. Please try again.")
                
        except KeyboardInterrupt:
            print("\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
    except Exception as e:
        print(f"❌ Error: {str(e)}")
