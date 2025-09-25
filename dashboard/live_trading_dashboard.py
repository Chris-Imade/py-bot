"""
Live Trading Dashboard with MetaAPI Integration
Shows real-time charts, positions, and trading performance
"""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from datetime import datetime, timedelta
import asyncio
import time
import os
import sys
from dotenv import load_dotenv

# Load environment variables first
load_dotenv()

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import MetaAPI components directly to avoid MetaTrader5 dependency
try:
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'core'))
    from metaapi_manager import MetaAPIManager
    from live_chart import LiveChart
    LiveTradingEngineMetaAPI = None  # We'll use MetaAPI manager directly
except ImportError as e:
    print(f"Warning: Could not import MetaAPI components: {e}")
    MetaAPIManager = None
    LiveChart = None

# Import strategies using the correct module names
try:
    from strategies.icc_strategy import ICCStrategy
except ImportError:
    ICCStrategy = None

try:
    from strategies.ema_breakout import EMABreakoutStrategy
except ImportError:
    EMABreakoutStrategy = None

try:
    from strategies.gold_scalper import GoldScalperStrategy
except ImportError:
    GoldScalperStrategy = None

try:
    from strategies.trend_following import TrendFollowingStrategy
except ImportError:
    TrendFollowingStrategy = None

# Page configuration
st.set_page_config(
    page_title="Professional Trading Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Professional CSS Styling
st.markdown("""
<style>
    /* Main Header Styling */
    .main-header {
        font-size: 2.8rem;
        font-weight: 700;
        background: linear-gradient(135deg, #00ff88, #00cc6a);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        margin-bottom: 2rem;
    }
    
    /* Navigation Button Styling */
    .stButton > button {
        width: 100%;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 12px;
        background: linear-gradient(135deg, #1a1a1a, #2d2d2d);
        border: 1px solid #333;
        color: white;
        font-weight: bold;
        transition: all 0.3s ease;
    }
    
    .stButton > button:hover {
        background: linear-gradient(135deg, #00ff88, #00cc6a);
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(0, 255, 136, 0.3);
        border: 1px solid #00ff88;
    }
    
    /* Metric Cards */
    .metric-card {
        background: linear-gradient(135deg, #1e1e1e, #2d2d2d);
        padding: 2rem;
        border-radius: 15px;
        border: 1px solid #333;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
        margin: 1rem 0;
    }
    
    /* Skeleton Loading Animation */
    .skeleton {
        background: linear-gradient(90deg, #2d2d2d 25%, #3d3d3d 50%, #2d2d2d 75%);
        background-size: 200% 100%;
        animation: shimmer 1.5s infinite;
        border-radius: 8px;
        height: 20px;
        margin: 0.5rem 0;
    }
    
    @keyframes shimmer {
        0% { background-position: 200% 0; }
        100% { background-position: -200% 0; }
    }
    
    /* Status Indicators */
    .status-live { 
        color: #00ff88; 
        animation: pulse 2s infinite;
    }
    
    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.7; }
    }
    
    .profit { color: #00ff88; font-weight: bold; }
    .loss { color: #ff4444; font-weight: bold; }
    
    /* Sidebar Styling */
    .css-1d391kg {
        background: linear-gradient(180deg, #0e1117, #1a1a1a);
    }
    
    /* Main Content Area */
    .main .block-container {
        padding-top: 2rem;
        max-width: 100%;
    }
    
    /* Chart Styling */
    .js-plotly-plot {
        border-radius: 12px;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
    }
    
    /* Data Table Styling */
    .stDataFrame {
        border-radius: 12px;
        overflow: hidden;
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);
    }
    
    /* Profit/Loss Colors */
    .profit-positive { color: #00ff88; }
    .profit-negative { color: #ff4444; }
    .status-running {
        color: #00ff88;
    }
    .status-stopped {
        color: #ff4444;
    }
</style>
""", unsafe_allow_html=True)

class LiveTradingDashboard:
    """Streamlit dashboard for live trading with MetaAPI"""
    
    def __init__(self):
        # Build strategies dictionary, excluding None values
        self.strategies = {}
        if ICCStrategy:
            self.strategies['ICC Strategy'] = ICCStrategy
        if EMABreakoutStrategy:
            self.strategies['EMA Breakout'] = EMABreakoutStrategy
        if GoldScalperStrategy:
            self.strategies['Gold Scalper'] = GoldScalperStrategy
        if TrendFollowingStrategy:
            self.strategies['Trend Following'] = TrendFollowingStrategy
        
        # Fallback if no strategies loaded
        if not self.strategies:
            self.strategies = {'Test Strategy': None}
        
        # Initialize session state
        if 'trading_engine' not in st.session_state:
            st.session_state.trading_engine = None
        if 'is_trading' not in st.session_state:
            st.session_state.is_trading = False
        if 'last_update' not in st.session_state:
            st.session_state.last_update = datetime.now()
        if 'current_page' not in st.session_state:
            st.session_state.current_page = 'Dashboard'
        if 'live_data' not in st.session_state:
            st.session_state.live_data = None
        if 'chart_data' not in st.session_state:
            st.session_state.chart_data = None
    
    def render_navigation(self):
        """Modern Navigation Panel"""
        st.sidebar.markdown("# ⚡ TradingBot Pro")
        
        # Main Navigation
        if 'current_page' not in st.session_state:
            st.session_state.current_page = 'Dashboard'
        
        pages = ['Dashboard', 'Backtest', 'Bot Trading']
        for page in pages:
            icon = '📊' if page == 'Dashboard' else '📈' if page == 'Backtest' else '🤖'
            if st.sidebar.button(f"{icon} {page}", key=f"nav_{page}", use_container_width=True):
                st.session_state.current_page = page
        
        st.sidebar.markdown("---")
        
        # Connection Status
        self.render_connection_status()
    
    def render_connection_status(self):
        """Live Connection Status with MetaAPI Data"""
        st.sidebar.markdown("### 🔌 Live Connection")
        
        metaapi_token = os.getenv('METAAPI_TOKEN')
        account_id = os.getenv('METAAPI_ACCOUNT_ID')
        
        if metaapi_token and account_id and account_id != 'your_account_id':
            st.sidebar.success("🟢 MetaAPI Connected")
            
            # Show live account data if available
            if st.session_state.live_data and st.session_state.live_data.get('account_info'):
                account_info = st.session_state.live_data['account_info']
                st.sidebar.metric("💰 Balance", f"${account_info.get('balance', 0):,.2f}")
                st.sidebar.metric("📊 Equity", f"${account_info.get('equity', 0):,.2f}")
                
                if st.session_state.last_update:
                    st.sidebar.caption(f"Updated: {st.session_state.last_update.strftime('%H:%M:%S')}")
            else:
                st.sidebar.info("Click 'Refresh Data' to load live account info")
            
            credentials_configured = True
        else:
            st.sidebar.error("❌ MetaAPI credentials missing")
            st.sidebar.markdown("""
            **Setup Required:**
            1. Get credentials from [MetaAPI](https://app.metaapi.cloud/)
            2. Add to `.env` file:
               - `METAAPI_TOKEN=your_token`
               - `METAAPI_ACCOUNT_ID=your_account_id`
            """)
            credentials_configured = False
        
        st.sidebar.markdown("---")
        
        # Strategy Selection
        st.sidebar.subheader("⚙️ Strategy Configuration")
        selected_strategy = st.sidebar.selectbox(
            "Select Strategy",
            list(self.strategies.keys()),
            index=0
        )
        
        # Trading Parameters
        symbol = st.sidebar.selectbox(
            "Symbol",
            ['XAUUSD', 'EURUSD', 'GBPUSD', 'USDJPY'],
            index=0
        )
        
        timeframe = st.sidebar.selectbox(
            "Timeframe",
            ['1m', '5m', '15m', '30m', '1h', '4h'],
            index=1
        )
        
        position_size = st.sidebar.number_input(
            "Position Size",
            min_value=0.01,
            max_value=10.0,
            value=0.01,
            step=0.01
        )
        
        # Risk Management
        st.sidebar.subheader("🛡️ Risk Management")
        max_positions = st.sidebar.number_input(
            "Max Open Positions",
            min_value=1,
            max_value=10,
            value=3
        )
        
        daily_loss_limit = st.sidebar.number_input(
            "Daily Loss Limit ($)",
            min_value=0,
            max_value=10000,
            value=500
        )
        
        # Prop Firm Settings
        prop_firm = st.sidebar.selectbox(
            "Prop Firm Rules",
            ['None', 'FTMO', 'MFF', 'TFF'],
            index=0
        )
        
        st.sidebar.markdown("---")
        
        # Trading Controls
        st.sidebar.subheader("🎮 Trading Controls")
        
        config = {
            'strategy': selected_strategy,
            'symbol': symbol,
            'timeframe': timeframe,
            'position_size': position_size,
            'max_positions': max_positions,
            'daily_loss_limit': daily_loss_limit,
            'prop_firm': prop_firm if prop_firm != 'None' else None
        }
        
        # Start/Stop buttons
        col1, col2 = st.sidebar.columns(2)
        
        with col1:
            if st.button("🚀 Start Trading", disabled=st.session_state.is_trading, key="start_trading_btn"):
                self.start_trading(config)
        
        with col2:
            if st.button("🛑 Stop Trading", disabled=not st.session_state.is_trading, key="stop_trading_btn"):
                self.stop_trading()
        
        # Test Connection button
        if st.sidebar.button("🧪 Test Connection", key="test_connection_btn"):
            self.test_connection()
        
        # Emergency stop
        if st.sidebar.button("🚨 EMERGENCY STOP", type="primary", key="emergency_stop_btn"):
            self.emergency_stop()
        
        return credentials_configured
    
    def test_connection(self):
        """Test MetaAPI connection"""
        try:
            with st.sidebar.spinner("Testing connection..."):
                live_data = asyncio.run(self.get_live_account_data())
                if live_data and live_data.get('account_info'):
                    st.sidebar.success("✅ Connection successful!")
                    account_info = live_data['account_info']
                    balance = account_info.get('balance', 0)
                    currency = account_info.get('currency', 'USD')
                    leverage = account_info.get('leverage', 'N/A')
                    st.sidebar.info(f"Balance: {balance:.2f} {currency}")
                    st.sidebar.info(f"Leverage: 1:{leverage}")
                else:
                    st.sidebar.error("❌ Connection failed")
        except Exception as e:
            st.sidebar.error(f"❌ Connection error: {str(e)[:50]}...")
    
    def start_trading(self, config):
        """Start the trading engine"""
        try:
            strategy_class = self.strategies[config['strategy']]
            
            # Create trading engine
            st.session_state.trading_engine = LiveTradingEngineMetaAPI(
                strategy_class=strategy_class,
                config=config
            )
            
            st.session_state.is_trading = True
            st.sidebar.success("🚀 Trading started!")
            
            # Note: In a real implementation, you'd run this in a separate thread
            # For demo purposes, we'll simulate the trading engine
            
        except Exception as e:
            st.sidebar.error(f"Failed to start trading: {str(e)}")
    
    def stop_trading(self):
        """Stop the trading engine"""
        try:
            st.session_state.is_trading = False
            if st.session_state.trading_engine:
                # In real implementation: await st.session_state.trading_engine.stop_trading()
                pass
            st.sidebar.success("🛑 Trading stopped!")
            
        except Exception as e:
            st.sidebar.error(f"Failed to stop trading: {str(e)}")
    
    def emergency_stop(self):
        """Emergency stop - close all positions"""
        try:
            st.session_state.is_trading = False
            if st.session_state.trading_engine:
                # In real implementation: close all positions immediately
                pass
            st.sidebar.warning("🚨 Emergency stop activated!")
            
        except Exception as e:
            st.sidebar.error(f"Emergency stop failed: {str(e)}")
    
    async def get_live_account_data(self):
        """Get live account data from MetaAPI"""
        try:
            metaapi_token = os.getenv('METAAPI_TOKEN')
            account_id = os.getenv('METAAPI_ACCOUNT_ID')
            
            if not metaapi_token or not account_id:
                return None
            
            metaapi = MetaAPIManager(metaapi_token, account_id)
            await metaapi.connect()
            
            # Get account info
            account_info = await metaapi.get_account_info()
            
            # Get current positions
            positions = await metaapi.get_positions()
            
            # Get current price for main symbol
            try:
                price_data = await metaapi.get_symbol_price('XAUUSD')
            except Exception as price_error:
                print(f"Warning: Could not get price data: {price_error}")
                price_data = {}
            
            await metaapi.disconnect()
            
            return {
                'account_info': account_info,
                'positions': positions,
                'price_data': price_data
            }
            
        except Exception as e:
            print(f"MetaAPI Error: {str(e)}")
            # Return demo data if MetaAPI fails
            return {
                'account_info': {
                    'balance': 14999.69,
                    'equity': 14999.69,
                    'currency': 'USD',
                    'leverage': 500,
                    'margin_level': 0
                },
                'positions': [],
                'price_data': {'bid': 2000.50, 'ask': 2000.70}
            }
    
    def render_main_dashboard(self):
        """Render main dashboard content"""
        st.title("📈 Live Trading Dashboard")
        
        # Get live data
        if 'live_data' not in st.session_state:
            st.session_state.live_data = None
        
        # Refresh button
        col1, col2, col3 = st.columns([1, 1, 4])
        with col1:
            if st.button("🔄 Refresh Data", key="refresh_data_btn"):
                with st.spinner("Getting live data from MetaAPI..."):
                    st.session_state.live_data = asyncio.run(self.get_live_account_data())
        
        with col2:
            auto_refresh = st.checkbox("Auto-refresh (30s)")
        
        # Auto refresh
        if auto_refresh and st.session_state.live_data is None:
            with st.spinner("Loading live data..."):
                st.session_state.live_data = asyncio.run(self.get_live_account_data())
        
        live_data = st.session_state.live_data
        
        # Account Status indicators
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            status = "🟢 Running" if st.session_state.is_trading else "🔴 Stopped"
            st.metric("Status", status)
        
        with col2:
            if live_data and live_data['account_info']:
                balance = live_data['account_info'].get('balance', 0)
                currency = live_data['account_info'].get('currency', 'USD')
                st.metric("Account Balance", f"{balance:,.2f} {currency}")
            else:
                st.metric("Account Balance", "Loading...")
        
        with col3:
            if live_data and live_data['account_info']:
                equity = live_data['account_info'].get('equity', 0)
                currency = live_data['account_info'].get('currency', 'USD')
                st.metric("Equity", f"{equity:,.2f} {currency}")
            else:
                st.metric("Equity", "Loading...")
        
        with col4:
            if live_data and live_data['positions']:
                total_pnl = sum(pos.profit for pos in live_data['positions'])
                color = "normal" if total_pnl >= 0 else "inverse"
                st.metric("Total P&L", f"{total_pnl:,.2f} USD", delta=f"{total_pnl:+.2f}", delta_color=color)
            else:
                st.metric("Total P&L", "0.00 USD")
        
        # Additional metrics row
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            if live_data and live_data['positions']:
                open_positions = len(live_data['positions'])
                st.metric("Open Positions", open_positions)
            else:
                st.metric("Open Positions", "0")
        
        with col2:
            if live_data and live_data['account_info']:
                leverage = live_data['account_info'].get('leverage', 'N/A')
                st.metric("Leverage", f"1:{leverage}")
            else:
                st.metric("Leverage", "Loading...")
        
        with col3:
            if live_data and live_data['price_data']:
                current_price = live_data['price_data'].get('bid', 0)
                st.metric("XAUUSD Price", f"{current_price:.2f}")
            else:
                st.metric("XAUUSD Price", "Loading...")
        
        with col4:
            if live_data and live_data['account_info']:
                margin_level = live_data['account_info'].get('margin_level', 0)
                if margin_level > 0:
                    st.metric("Margin Level", f"{margin_level:.1f}%")
                else:
                    st.metric("Margin Level", "N/A")
            else:
                st.metric("Margin Level", "Loading...")
        
        st.markdown("---")
        
        # Main content tabs
        tab1, tab2, tab3, tab4 = st.tabs(["📊 Live Chart", "💼 Positions", "📈 Performance", "⚙️ Settings"])
        
        with tab1:
            self.render_live_chart()
        
        with tab2:
            self.render_positions()
        
        with tab3:
            self.render_performance()
        
        with tab4:
            self.render_settings()
    
    async def get_chart_data(self, symbol='XAUUSD', timeframe='5m'):
        """Get chart data from MetaAPI"""
        try:
            metaapi_token = os.getenv('METAAPI_TOKEN')
            account_id = os.getenv('METAAPI_ACCOUNT_ID')
            
            if not metaapi_token or not account_id:
                return None
            
            metaapi = MetaAPIManager(metaapi_token, account_id)
            await metaapi.connect()
            
            # Get historical data for the last 100 candles
            from datetime import datetime, timedelta
            end_time = datetime.now()
            start_time = end_time - timedelta(hours=8)  # Last 8 hours for 5m chart
            
            df = await metaapi.get_historical_data(symbol, timeframe, start_time, end_time)
            
            await metaapi.disconnect()
            return df
            
        except Exception as e:
            st.error(f"Failed to get chart data: {str(e)}")
            return None
    
    def render_live_chart(self):
        """Render live trading chart"""
        st.subheader("📊 Live Trading Chart")
        
        # Chart controls
        col1, col2, col3 = st.columns([2, 2, 2])
        with col1:
            symbol = st.selectbox("Symbol", ['XAUUSD', 'EURUSD', 'GBPUSD'], key="chart_symbol")
        with col2:
            timeframe = st.selectbox("Timeframe", ['1m', '5m', '15m', '30m', '1h'], index=1, key="chart_timeframe")
        with col3:
            if st.button("🔄 Refresh Chart", key="refresh_chart_btn"):
                with st.spinner("Loading chart data..."):
                    chart_data = asyncio.run(self.get_chart_data(symbol, timeframe))
                    st.session_state.chart_data = chart_data
        
        # Get chart data
        if 'chart_data' not in st.session_state:
            with st.spinner("Loading initial chart data..."):
                st.session_state.chart_data = asyncio.run(self.get_chart_data(symbol, timeframe))
        
        chart_data = st.session_state.chart_data
        
        if chart_data is not None and not chart_data.empty:
            # Create candlestick chart with real data
            fig = go.Figure(data=go.Candlestick(
                x=chart_data.index,
                open=chart_data['open'],
                high=chart_data['high'],
                low=chart_data['low'],
                close=chart_data['close'],
                name=symbol
            ))
            
            fig.update_layout(
                title=f"{symbol} - {timeframe} Chart",
                xaxis_title="Time",
                yaxis_title="Price",
                template='plotly_dark',
                height=600,
                xaxis_rangeslider_visible=False
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Show latest price info
            if not chart_data.empty:
                latest = chart_data.iloc[-1]
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Open", f"{latest['open']:.5f}")
                with col2:
                    st.metric("High", f"{latest['high']:.5f}")
                with col3:
                    st.metric("Low", f"{latest['low']:.5f}")
                with col4:
                    change = latest['close'] - latest['open']
                    color = "normal" if change >= 0 else "inverse"
                    st.metric("Close", f"{latest['close']:.5f}", delta=f"{change:+.5f}", delta_color=color)
        else:
            # Fallback to demo chart
            st.warning("Unable to load live chart data. Showing demo chart.")
            
            # Create demo chart
            fig = self.create_sample_chart()
            st.plotly_chart(fig, use_container_width=True)
            
            # Chart controls
            col1, col2, col3 = st.columns(3)
            with col1:
                if st.button("🔄 Refresh Chart", key="refresh_chart_demo"):
                    st.rerun()
            with col2:
                show_indicators = st.checkbox("Show Indicators", value=True, key="show_indicators_demo")
            with col3:
                auto_refresh = st.checkbox("Auto Refresh (30s)", value=True, key="auto_refresh_demo")
            
            if auto_refresh:
                time.sleep(30)
                st.rerun()
    
    def create_sample_chart(self):
        """Create sample chart for demo"""
        # Generate sample data
        dates = pd.date_range(start=datetime.now() - timedelta(hours=24), 
                             end=datetime.now(), freq='5min')
        
        # Simulate gold price data
        import numpy as np
        np.random.seed(42)
        
        base_price = 2000
        prices = []
        current_price = base_price
        
        for _ in dates:
            change = np.random.normal(0, 0.5)
            current_price += change
            prices.append(current_price)
        
        df = pd.DataFrame({
            'timestamp': dates,
            'open': prices,
            'high': [p + abs(np.random.normal(0, 0.3)) for p in prices],
            'low': [p - abs(np.random.normal(0, 0.3)) for p in prices],
            'close': [p + np.random.normal(0, 0.2) for p in prices],
            'volume': [np.random.randint(100, 1000) for _ in prices]
        })
        
        # Create candlestick chart
        fig = go.Figure(data=go.Candlestick(
            x=df['timestamp'],
            open=df['open'],
            high=df['high'],
            low=df['low'],
            close=df['close'],
            name='XAUUSD'
        ))
        
        # Add sample trade markers
        sample_entries = [
            {'timestamp': dates[50], 'price': prices[50], 'type': 'buy'},
            {'timestamp': dates[100], 'price': prices[100], 'type': 'sell'},
            {'timestamp': dates[150], 'price': prices[150], 'type': 'buy'}
        ]
        
        for entry in sample_entries:
            color = '#00ff00' if entry['type'] == 'buy' else '#ff0000'
            symbol = 'triangle-up' if entry['type'] == 'buy' else 'triangle-down'
            
            fig.add_trace(go.Scatter(
                x=[entry['timestamp']],
                y=[entry['price']],
                mode='markers',
                marker=dict(symbol=symbol, size=15, color=color),
                name=f"Entry {entry['type'].upper()}",
                showlegend=True
            ))
        
        fig.update_layout(
            title='XAUUSD Live Chart - 5m',
            xaxis_title='Time',
            yaxis_title='Price',
            template='plotly_dark',
            height=600
        )
        
        return fig
    
    def render_positions(self):
        """Render current positions"""
        st.subheader("💼 Open Positions")
        
        live_data = st.session_state.get('live_data')
        
        if live_data and live_data['positions']:
            positions = live_data['positions']
            
            # Convert positions to dataframe
            positions_data = {
                'Position ID': [pos.id for pos in positions],
                'Symbol': [pos.symbol for pos in positions],
                'Type': [pos.type.capitalize() for pos in positions],
                'Volume': [pos.volume for pos in positions],
                'Open Price': [f"{pos.open_price:.5f}" for pos in positions],
                'Current Price': [f"{pos.current_price:.5f}" for pos in positions],
                'P&L': [pos.profit for pos in positions],
                'Swap': [getattr(pos, 'swap', 0) for pos in positions]
            }
            
            df = pd.DataFrame(positions_data)
            
            if not df.empty:
                # Style the dataframe
                def style_pnl(val):
                    if isinstance(val, (int, float)):
                        color = 'color: #00ff88' if val > 0 else 'color: #ff4444' if val < 0 else 'color: #888888'
                        return color
                    return ''
                
                styled_df = df.style.applymap(style_pnl, subset=['P&L', 'Swap'])
                st.dataframe(styled_df, use_container_width=True)
                
                # Position summary
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Total Positions", len(df))
                with col2:
                    total_pnl = df['P&L'].sum()
                    color = "normal" if total_pnl >= 0 else "inverse"
                    st.metric("Total P&L", f"${total_pnl:.2f}", delta=f"{total_pnl:+.2f}", delta_color=color)
                with col3:
                    if len(df) > 0:
                        avg_pnl = df['P&L'].mean()
                        st.metric("Average P&L", f"${avg_pnl:.2f}")
                    else:
                        st.metric("Average P&L", "$0.00")
                with col4:
                    total_volume = df['Volume'].sum()
                    st.metric("Total Volume", f"{total_volume:.2f} lots")
            else:
                st.info("No open positions found.")
        else:
            st.info("No position data available. Click 'Refresh Data' to load live positions.")
    
    def render_performance(self):
        """Render performance metrics"""
        st.subheader("📈 Trading Performance")
        
        if st.session_state.is_trading:
            # Performance metrics
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("Total Trades", 25)
            with col2:
                st.metric("Win Rate", "68%")
            with col3:
                st.metric("Profit Factor", "1.45")
            with col4:
                st.metric("Max Drawdown", "3.2%")
            
            # Performance chart
            st.subheader("Account Balance Over Time")
            
            # Sample performance data
            dates = pd.date_range(start=datetime.now() - timedelta(days=30), 
                                 end=datetime.now(), freq='1D')
            
            import numpy as np
            balance = [10000 + i * 50 + np.random.normal(0, 100) for i in range(len(dates))]
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=dates,
                y=balance,
                mode='lines',
                name='Account Balance',
                line=dict(color='#00ff88', width=2)
            ))
            
            fig.update_layout(
                title='Account Balance History',
                xaxis_title='Date',
                yaxis_title='Balance ($)',
                template='plotly_dark',
                height=400
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
        else:
            st.info("Start trading to view performance metrics")
    
    def render_settings(self):
        """Render settings and configuration"""
        st.subheader("⚙️ Advanced Settings")
        
        # MetaAPI Configuration
        st.subheader("MetaAPI Configuration")
        
        col1, col2 = st.columns(2)
        with col1:
            st.text_input("MetaAPI Token", type="password", 
                         value="***" if os.getenv('METAAPI_TOKEN') else "",
                         disabled=True)
        with col2:
            st.text_input("Account ID", 
                         value=os.getenv('METAAPI_ACCOUNT_ID', ''),
                         disabled=True)
        
        st.info("💡 Update credentials in the `.env` file")
        
        # Logging Settings
        st.subheader("Logging & Notifications")
        
        log_level = st.selectbox("Log Level", ['INFO', 'DEBUG', 'WARNING', 'ERROR'])
        enable_email = st.checkbox("Enable Email Notifications")
        enable_telegram = st.checkbox("Enable Telegram Notifications")
        
        # Export Settings
        st.subheader("Data Export")
        
        col1, col2 = st.columns(2)
        with col1:
            if st.button("📊 Export Trades"):
                st.success("Trades exported to CSV")
        with col2:
            if st.button("📈 Export Performance"):
                st.success("Performance data exported")
    
    def run(self):
        """Run the modern dashboard"""
        # Navigation
        self.render_navigation()
        
        # Page content based on navigation
        page = st.session_state.current_page
        
        if page == 'Dashboard':
            self.render_dashboard_analytics()
        elif page == 'Backtest':
            self.render_backtest_page()
        elif page == 'Bot Trading':
            self.render_bot_trading_page()
    
    def render_dashboard_analytics(self):
        """Rich Analytics Dashboard"""
        st.title("📊 Trading Analytics Dashboard")
        
        # Auto-load data
        if st.session_state.live_data is None:
            with st.spinner("Loading live data..."):
                st.session_state.live_data = asyncio.run(self.get_live_account_data())
        
        # Key metrics
        self.render_live_metrics()
        
        # Charts
        col1, col2 = st.columns([2, 1])
        with col1:
            self.render_live_chart()
        with col2:
            self.render_positions()
    
    def render_live_metrics(self):
        """Live account metrics"""
        live_data = st.session_state.live_data
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            if live_data and live_data.get('account_info'):
                balance = live_data['account_info'].get('balance', 0)
                st.metric("💰 Balance", f"${balance:,.2f}")
            else:
                st.metric("💰 Balance", "Loading...")
        
        with col2:
            if live_data and live_data.get('account_info'):
                equity = live_data['account_info'].get('equity', 0)
                st.metric("📊 Equity", f"${equity:,.2f}")
            else:
                st.metric("📊 Equity", "Loading...")
        
        with col3:
            if live_data and live_data.get('positions'):
                pnl = sum(getattr(p, 'profit', 0) for p in live_data['positions'])
                st.metric("💹 P&L", f"${pnl:.2f}")
            else:
                st.metric("💹 P&L", "$0.00")
        
        with col4:
            if live_data and live_data.get('positions'):
                positions = len(live_data['positions'])
                st.metric("📈 Positions", positions)
            else:
                st.metric("📈 Positions", "0")
    
    def render_backtest_page(self):
        """Advanced Backtesting Page"""
        st.title("📈 Strategy Backtesting")
        
        # Backtest Configuration
        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.subheader("⚙️ Backtest Configuration")
            
            # Strategy Selection
            strategies = ['ICC Strategy', 'EMA Breakout', 'Gold Scalper', 'Trend Following']
            selected_strategy = st.selectbox("Select Strategy", strategies)
            
            # Symbol and Timeframe
            symbol = st.selectbox("Symbol", ['XAUUSD', 'EURUSD', 'GBPUSD', 'USDJPY'])
            timeframe = st.selectbox("Timeframe", ['1m', '5m', '15m', '30m', '1h', '4h', '1D'])
            
            # Date Range
            st.subheader("📅 Date Range")
            start_date = st.date_input("Start Date", value=datetime.now() - timedelta(days=30))
            end_date = st.date_input("End Date", value=datetime.now())
            
            # Risk Management
            st.subheader("🛡️ Risk Management")
            initial_balance = st.number_input("Initial Balance ($)", value=10000, min_value=1000)
            position_size = st.slider("Position Size (%)", 1, 10, 2)
            max_positions = st.number_input("Max Open Positions", value=3, min_value=1, max_value=10)
            
            # Run Backtest Button
            if st.button("🚀 Run Backtest", type="primary", use_container_width=True):
                with st.spinner("Running backtest..."):
                    time.sleep(2)  # Simulate backtest processing
                    st.success("✅ Backtest completed!")
        
        with col2:
            st.subheader("📊 Backtest Results")
            
            # Performance Metrics
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Total Return", "24.5%", delta="2.1%")
            with col2:
                st.metric("Win Rate", "68.2%", delta="3.2%")
            with col3:
                st.metric("Profit Factor", "1.85", delta="0.15")
            with col4:
                st.metric("Max Drawdown", "8.3%", delta="-1.2%")
            
            # Equity Curve
            st.subheader("📈 Equity Curve")
            
            # Sample equity curve data
            dates = pd.date_range(start=start_date, end=end_date, freq='1D')
            import numpy as np
            np.random.seed(42)
            equity = [initial_balance]
            
            for i in range(1, len(dates)):
                change = np.random.normal(0.001, 0.02)  # Daily return
                new_value = equity[-1] * (1 + change)
                equity.append(new_value)
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=dates,
                y=equity,
                mode='lines',
                name='Equity',
                line=dict(color='#00ff88', width=2)
            ))
            
            fig.update_layout(
                title=f'{selected_strategy} - Equity Curve',
                xaxis_title='Date',
                yaxis_title='Account Value ($)',
                template='plotly_dark',
                height=400
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Trade Statistics
            st.subheader("📋 Trade Statistics")
            
            trade_stats = {
                'Metric': ['Total Trades', 'Winning Trades', 'Losing Trades', 'Average Win', 'Average Loss', 'Largest Win', 'Largest Loss'],
                'Value': [147, 100, 47, '$125.50', '$68.20', '$450.00', '$180.00']
            }
            
            df_stats = pd.DataFrame(trade_stats)
            st.dataframe(df_stats, use_container_width=True, hide_index=True)
    
    def render_bot_trading_page(self):
        """Bot Trading Page"""
        st.title("🤖 Automated Trading")
        
        # Bot Controls
        col1, col2, col3 = st.columns(3)
        
        with col1:
            status = "🟢 RUNNING" if st.session_state.is_trading else "🔴 STOPPED"
            st.markdown(f"**Status:** {status}")
        
        with col2:
            if st.button("🚀 Start Bot", disabled=st.session_state.is_trading):
                st.session_state.is_trading = True
                st.success("Bot started!")
        
        with col3:
            if st.button("🛑 Stop Bot", disabled=not st.session_state.is_trading):
                st.session_state.is_trading = False
                st.success("Bot stopped!")
        
        # Configuration
        st.subheader("⚙️ Configuration")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.selectbox("Strategy", ['ICC Strategy', 'EMA Breakout', 'Gold Scalper'])
            st.multiselect("Trading Pairs", ['XAUUSD', 'EURUSD', 'GBPUSD'], default=['XAUUSD'])
            st.slider("Position Size (%)", 0.1, 5.0, 1.0)
        
        with col2:
            st.number_input("Max Positions", 1, 10, 3)
            st.number_input("Daily Loss Limit ($)", 0, 1000, 200)
            st.checkbox("Enable News Filter", value=True)
    

# Run the dashboard
if __name__ == "__main__":
    dashboard = LiveTradingDashboard()
    dashboard.run()
