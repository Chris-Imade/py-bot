import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path to import modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from strategies import get_strategy, list_strategies, STRATEGY_REGISTRY
from core.backtest import BacktestEngine
from core.data_loader import DataLoader
from core.analytics import TradingAnalytics
from core.prop_firm_rules import PropFirmRulesEngine, get_prop_firm_challenge, PROP_FIRM_CHALLENGES
from core.paper_trading import PaperTradingEngine
from core.live_trading import LiveTradingEngine

# Configure Streamlit page
st.set_page_config(
    page_title="Gold Trading Bot - Prop Firm Challenge",
    page_icon="🥇",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'backtest_results' not in st.session_state:
    st.session_state.backtest_results = {}
if 'paper_trading_engine' not in st.session_state:
    st.session_state.paper_trading_engine = None
if 'live_trading_engine' not in st.session_state:
    st.session_state.live_trading_engine = None
if 'prop_firm_engine' not in st.session_state:
    st.session_state.prop_firm_engine = None

def main():
    """Main dashboard application."""
    st.title("🥇 Gold Trading Bot - Prop Firm Challenge")
    st.markdown("Advanced trading bot with multiple strategies optimized for prop firm challenges")
    
    # Sidebar for navigation and controls
    with st.sidebar:
        st.header("🎛️ Control Panel")
        
        # Mode selection
        mode = st.selectbox(
            "Trading Mode",
            ["Backtest", "Paper Trading", "Live Trading", "Prop Firm Analysis"],
            help="Select the trading mode"
        )
        
        # Strategy selection
        st.subheader("Strategy Configuration")
        strategy_name = st.selectbox(
            "Select Strategy",
            list_strategies(),
            help="Choose a trading strategy"
        )
        
        # Timeframe selection
        timeframe = st.selectbox(
            "Timeframe",
            ["1m", "5m", "15m", "30m", "1h", "4h", "1d"],
            index=1,  # Default to 5m
            help="Select trading timeframe"
        )
        
        # Symbol selection
        symbol = st.selectbox(
            "Symbol",
            ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY"],
            help="Select trading symbol"
        )
        
        # Prop firm challenge selection
        if mode == "Prop Firm Analysis":
            challenge_name = st.selectbox(
                "Prop Firm Challenge",
                list(PROP_FIRM_CHALLENGES.keys()),
                help="Select prop firm challenge"
            )
    
    # Main content based on selected mode
    if mode == "Backtest":
        show_backtest_page(strategy_name, timeframe, symbol)
    elif mode == "Paper Trading":
        show_paper_trading_page(strategy_name, timeframe, symbol)
    elif mode == "Live Trading":
        show_live_trading_page(strategy_name, timeframe, symbol)
    elif mode == "Prop Firm Analysis":
        show_prop_firm_page(strategy_name, timeframe, symbol, challenge_name)

def show_backtest_page(strategy_name: str, timeframe: str, symbol: str):
    """Show backtest page."""
    st.header("📊 Strategy Backtesting")
    
    col1, col2 = st.columns([2, 1])
    
    with col2:
        st.subheader("Backtest Settings")
        
        # Date range selection
        end_date = st.date_input("End Date", datetime.now().date())
        start_date = st.date_input("Start Date", end_date - timedelta(days=30))
        
        # Backtest parameters
        initial_balance = st.number_input("Initial Balance ($)", value=100000, min_value=1000)
        risk_per_trade = st.slider("Risk per Trade (%)", 0.5, 5.0, 2.0, 0.1) / 100
        commission = st.number_input("Commission (%)", value=0.01, min_value=0.0, max_value=1.0, step=0.01) / 100
        
        # Strategy parameters (dynamic based on selected strategy)
        st.subheader("Strategy Parameters")
        strategy_params = get_strategy_parameters(strategy_name)
        
        # Run backtest button
        if st.button("🚀 Run Backtest", type="primary"):
            run_backtest(strategy_name, timeframe, symbol, start_date, end_date, 
                        initial_balance, risk_per_trade, commission, strategy_params)
    
    with col1:
        # Display backtest results
        if st.session_state.backtest_results:
            display_backtest_results()
        else:
            st.info("Configure settings and click 'Run Backtest' to see results")

def get_strategy_parameters(strategy_name: str) -> dict:
    """Get strategy-specific parameters for UI configuration."""
    params = {}
    
    if strategy_name == "ICC_Strategy":
        params = {
            'ema_fast': st.number_input("Fast EMA", value=9, min_value=5, max_value=50),
            'ema_slow': st.number_input("Slow EMA", value=21, min_value=10, max_value=100),
            'atr_period': st.number_input("ATR Period", value=14, min_value=5, max_value=50),
            'atr_multiplier': st.number_input("ATR Multiplier", value=1.5, min_value=0.5, max_value=5.0, step=0.1)
        }
    elif strategy_name == "EMA_Breakout":
        params = {
            'ema_fast': st.number_input("Fast EMA", value=9, min_value=5, max_value=50),
            'ema_medium': st.number_input("Medium EMA", value=21, min_value=10, max_value=100),
            'ema_slow': st.number_input("Slow EMA", value=50, min_value=20, max_value=200),
            'atr_period': st.number_input("ATR Period", value=14, min_value=5, max_value=50)
        }
    elif strategy_name == "Gold_Scalper":
        params = {
            'ema_fast': st.number_input("Fast EMA", value=14, min_value=5, max_value=50),
            'ema_slow': st.number_input("Slow EMA", value=28, min_value=10, max_value=100),
            'atr_period': st.number_input("ATR Period", value=14, min_value=5, max_value=50),
            'bb_period': st.number_input("Bollinger Bands Period", value=20, min_value=10, max_value=50)
        }
    elif strategy_name == "Trend_Following":
        params = {
            'atr_period': st.number_input("ATR Period", value=14, min_value=5, max_value=50),
            'supertrend_multiplier': st.number_input("Supertrend Multiplier", value=3.0, min_value=1.0, max_value=10.0, step=0.1),
            'adx_period': st.number_input("ADX Period", value=14, min_value=5, max_value=50),
            'adx_threshold': st.number_input("ADX Threshold", value=25, min_value=10, max_value=50)
        }
    
    return params

def run_backtest(strategy_name: str, timeframe: str, symbol: str, start_date, end_date,
                initial_balance: float, risk_per_trade: float, commission: float, 
                strategy_params: dict):
    """Run backtest with given parameters."""
    with st.spinner("Running backtest..."):
        try:
            # Load data
            data_loader = DataLoader()
            data = data_loader.get_historical_data(
                symbol=symbol,
                timeframe=timeframe,
                start_date=datetime.combine(start_date, datetime.min.time()),
                end_date=datetime.combine(end_date, datetime.min.time()),
                source="yahoo"
            )
            
            if data.empty:
                st.error("No data available for the selected period")
                return
            
            # Create strategy
            strategy = get_strategy(strategy_name, timeframe=timeframe, **strategy_params)
            
            # Run backtest
            backtest_engine = BacktestEngine(
                initial_balance=initial_balance,
                commission=commission,
                risk_per_trade=risk_per_trade
            )
            
            results = backtest_engine.run_backtest(strategy, data)
            
            # Analyze results
            analytics = TradingAnalytics()
            detailed_analytics = analytics.analyze_backtest_results(results)
            
            # Store results in session state
            st.session_state.backtest_results = {
                'results': results,
                'analytics': detailed_analytics,
                'charts': analytics.create_performance_charts(results, detailed_analytics)
            }
            
            st.success("Backtest completed successfully!")
            
        except Exception as e:
            st.error(f"Backtest failed: {str(e)}")

def display_backtest_results():
    """Display backtest results."""
    results = st.session_state.backtest_results['results']
    
    # Performance metrics
    st.subheader("📊 Performance Summary")
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Return", f"${results['total_return']:,.2f}", 
                 f"{results['total_return_pct']:.2f}%")
    with col2:
        st.metric("Win Rate", f"{results['win_rate']:.1f}%")
    with col3:
        st.metric("Max Drawdown", f"{results['max_drawdown']:.2f}%")
    with col4:
        st.metric("Sharpe Ratio", f"{results['sharpe_ratio']:.2f}")
    
    # Additional metrics
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Trades", results['total_trades'])
    with col2:
        st.metric("Profit Factor", f"{results['profit_factor']:.2f}")
    with col3:
        st.metric("Avg Trade", f"${results['avg_trade']:.2f}")
    with col4:
        st.metric("Largest Win", f"${results['largest_win']:.2f}")
    
    # Trade details
    if results['trades']:
        st.subheader("📋 Trade Details")
        trades_df = pd.DataFrame(results['trades'])
        st.dataframe(trades_df, use_container_width=True)

def show_paper_trading_page(strategy_name: str, timeframe: str, symbol: str):
    """Show paper trading page."""
    st.header("📈 Paper Trading")
    st.info("Paper trading with live data feeds - no real money at risk")

def show_live_trading_page(strategy_name: str, timeframe: str, symbol: str):
    """Show live trading page."""
    st.header("🔴 Live Trading")
    st.warning("⚠️ Live trading involves real money. Use at your own risk!")

def show_prop_firm_page(strategy_name: str, timeframe: str, symbol: str, challenge_name: str):
    """Show prop firm analysis page."""
    st.header("🏆 Prop Firm Challenge Analysis")
    
    # Challenge info
    challenge = get_prop_firm_challenge(challenge_name)
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Account Size", f"${challenge.account_size:,.0f}")
    with col2:
        st.metric("Profit Target", f"{challenge.profit_target}%")
    with col3:
        st.metric("Max Daily Loss", f"{challenge.max_daily_loss}%")
    with col4:
        st.metric("Max Total Loss", f"{challenge.max_total_loss}%")

if __name__ == "__main__":
    main()
