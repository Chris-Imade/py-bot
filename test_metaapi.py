#!/usr/bin/env python3
"""
Test MetaAPI Connection
Quick test script to verify MetaAPI integration
"""

import asyncio
import os
import sys
from dotenv import load_dotenv

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import MetaAPI manager directly to avoid MT5 dependency
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'core'))
from metaapi_manager import MetaAPIManager

async def test_metaapi_connection():
    """Test MetaAPI connection and basic functionality"""
    
    # Load environment variables
    load_dotenv()
    
    # Get credentials
    token = os.getenv('METAAPI_TOKEN')
    account_id = os.getenv('METAAPI_ACCOUNT_ID')
    
    print("🤖 MetaAPI Connection Test")
    print("=" * 50)
    
    if not token:
        print("❌ METAAPI_TOKEN not found in .env file")
        return False
    
    if not account_id or account_id == 'your_account_id':
        print("❌ METAAPI_ACCOUNT_ID not set in .env file")
        print("💡 Please add your account ID from https://app.metaapi.cloud/")
        return False
    
    print(f"✅ Token found: {token[:20]}...")
    print(f"✅ Account ID: {account_id}")
    print()
    
    # Test connection
    print("🔌 Testing MetaAPI connection...")
    
    try:
        # Create MetaAPI manager
        metaapi = MetaAPIManager(token, account_id)
        
        # Test connection
        print("⏳ Connecting to MetaAPI...")
        connected = await metaapi.connect()
        
        if not connected:
            print("❌ Failed to connect to MetaAPI")
            return False
        
        print("✅ Successfully connected to MetaAPI!")
        
        # Get account info
        print("\n📊 Account Information:")
        account_info = await metaapi.get_account_info()
        
        if account_info:
            print(f"   Account Name: {account_info.get('name', 'N/A')}")
            print(f"   Account Type: {account_info.get('account_type', 'N/A')}")
            print(f"   Balance: {account_info.get('balance', 0):.2f} {account_info.get('currency', 'USD')}")
            print(f"   Equity: {account_info.get('equity', 0):.2f} {account_info.get('currency', 'USD')}")
            print(f"   Leverage: 1:{account_info.get('leverage', 'N/A')}")
            print(f"   Server: {account_info.get('server', 'N/A')}")
        
        # Test price data
        print("\n💰 Testing Price Data:")
        price_data = await metaapi.get_symbol_price('XAUUSD')
        
        if price_data and price_data['bid'] > 0:
            print(f"   XAUUSD Bid: {price_data['bid']:.2f}")
            print(f"   XAUUSD Ask: {price_data['ask']:.2f}")
            print(f"   Spread: {(price_data['ask'] - price_data['bid']):.2f}")
            print(f"   Time: {price_data['time']}")
        else:
            print("   ⚠️  Could not retrieve price data")
        
        # Test historical data
        print("\n📈 Testing Historical Data:")
        from datetime import datetime, timedelta
        
        end_time = datetime.now()
        start_time = end_time - timedelta(hours=1)
        
        try:
            historical_data = await metaapi.get_historical_data('XAUUSD', '5m', start_time, end_time)
            
            if historical_data is not None and not historical_data.empty:
                print(f"   Retrieved {len(historical_data)} candles")
                print(f"   Latest Close: {historical_data['close'].iloc[-1]:.2f}")
                print(f"   Time Range: {historical_data.index[0]} to {historical_data.index[-1]}")
            else:
                print("   ⚠️  Could not retrieve historical data")
        except Exception as e:
            print(f"   ⚠️  Historical data test failed: {str(e)}")
            print("   (This may be due to missing pandas - basic trading will still work)")
        
        # Check open positions
        print("\n💼 Open Positions:")
        positions = await metaapi.get_positions()
        
        if positions:
            print(f"   Found {len(positions)} open positions:")
            for pos in positions:
                print(f"   - {pos.symbol} {pos.type} {pos.volume} lots, P&L: {pos.profit:.2f}")
        else:
            print("   No open positions")
        
        # Disconnect
        await metaapi.disconnect()
        print("\n✅ Test completed successfully!")
        print("\n🚀 Your MetaAPI integration is ready!")
        print("\nNext steps:")
        print("1. Run: python main.py dashboard-live")
        print("2. Or run: python main.py metaapi --strategy 'ICC Strategy'")
        
        return True
        
    except Exception as e:
        print(f"❌ Connection test failed: {str(e)}")
        print("\n🔧 Troubleshooting:")
        print("1. Check your MetaAPI token and account ID")
        print("2. Ensure your MT5 account is connected in MetaAPI dashboard")
        print("3. Verify your account has trading permissions")
        return False

def main():
    """Main test function"""
    try:
        result = asyncio.run(test_metaapi_connection())
        sys.exit(0 if result else 1)
    except KeyboardInterrupt:
        print("\n⏹️  Test interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Test failed with error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
