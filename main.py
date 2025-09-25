#!/usr/bin/env python3
"""
Gold Trading Bot - Main CLI Entry Point

A comprehensive prop trading bot with multiple strategies optimized for 
prop firm challenges like FTMO, MFF, and others.

Author: Gold Trading Bot Team
Version: 1.0.0
"""

import argparse
import logging
import sys
import os
from datetime import datetime, timedelta
from typing import Optional

# Add current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config import config
from strategies import get_strategy, list_strategies
from core import (
    DataLoader, BacktestEngine, TradingAnalytics, 
    PropFirmRulesEngine, get_prop_firm_challenge,
    PaperTradingEngine, LiveTradingEngine
)
from core.live_engine_metaapi import LiveTradingEngineMetaAPI

def setup_logging():
    """Setup logging configuration."""
    log_config = config.logging_config
    
    # Create logs directory if it doesn't exist
    log_dir = os.path.dirname(log_config.get('file', 'logs/trading_bot.log'))
    os.makedirs(log_dir, exist_ok=True)
    
    logging.basicConfig(
        level=getattr(logging, log_config.get('level', 'INFO')),
        format=log_config.get('format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s'),
        handlers=[
            logging.FileHandler(log_config.get('file', 'logs/trading_bot.log')),
            logging.StreamHandler(sys.stdout)
        ]
    )

def run_backtest(args):
    """Run strategy backtest."""
    logger = logging.getLogger(__name__)
    logger.info(f"Starting backtest for {args.strategy} on {args.symbol}")
    
    try:
        # Load data
        data_loader = DataLoader()
        
        end_date = datetime.now() if not args.end_date else datetime.strptime(args.end_date, '%Y-%m-%d')
        start_date = end_date - timedelta(days=args.days) if not args.start_date else datetime.strptime(args.start_date, '%Y-%m-%d')
        
        data = data_loader.get_historical_data(
            symbol=args.symbol,
            timeframe=args.timeframe,
            start_date=start_date,
            end_date=end_date,
            source=args.data_source
        )
        
        if data.empty:
            logger.error("No data available for the specified period")
            return
        
        logger.info(f"Loaded {len(data)} bars of data")
        
        # Get strategy parameters from config
        strategy_config = config.strategies.get(args.strategy, {})
        
        # Create strategy
        strategy = get_strategy(args.strategy, timeframe=args.timeframe, **strategy_config)
        
        # Create backtest engine
        backtest_config = config.backtest
        engine = BacktestEngine(
            initial_balance=args.balance,
            commission=backtest_config.get('commission', 0.0001),
            spread=backtest_config.get('spread', 0.0002),
            risk_per_trade=args.risk_per_trade
        )
        
        # Run backtest
        results = engine.run_backtest(strategy, data, start_date, end_date)
        
        # Display results
        print_backtest_results(results)
        
        # Save results if requested
        if args.save_results:
            save_backtest_results(results, args.strategy, args.symbol, args.timeframe)
        
    except Exception as e:
        logger.error(f"Backtest failed: {e}")
        sys.exit(1)

def run_paper_trading(args):
    """Run paper trading."""
    logger = logging.getLogger(__name__)
    logger.info(f"Starting paper trading for {args.strategy} on {args.symbol}")
    
    try:
        # Get strategy parameters from config
        strategy_config = config.strategies.get(args.strategy, {})
        
        # Create strategy
        strategy = get_strategy(args.strategy, timeframe=args.timeframe, **strategy_config)
        
        # Create paper trading engine
        paper_config = config.paper_trading
        engine = PaperTradingEngine(
            initial_balance=args.balance,
            symbol=args.symbol,
            commission=paper_config.get('commission', 0.0001),
            spread_pips=paper_config.get('spread_pips', 2.0),
            slippage_pips=paper_config.get('slippage_pips', 0.5),
            risk_per_trade=args.risk_per_trade,
            max_positions=args.max_positions
        )
        
        # Start paper trading
        if engine.start_paper_trading(strategy, args.timeframe, args.data_source):
            logger.info("Paper trading started successfully")
            print("Paper trading is running. Press Ctrl+C to stop.")
            
            try:
                while True:
                    # Display status periodically
                    import time
                    time.sleep(30)  # Update every 30 seconds
                    status = engine.get_trading_status()
                    print(f"Balance: ${status['current_balance']:,.2f} | "
                          f"Equity: ${status['current_equity']:,.2f} | "
                          f"Positions: {status['positions_count']} | "
                          f"Trades: {status['completed_trades']}")
                    
            except KeyboardInterrupt:
                logger.info("Stopping paper trading...")
                engine.stop_paper_trading()
                
                # Display final results
                final_status = engine.get_trading_status()
                perf_summary = engine.get_performance_summary()
                print_paper_trading_results(final_status, perf_summary)
        else:
            logger.error("Failed to start paper trading")
            
    except Exception as e:
        logger.error(f"Paper trading failed: {e}")
        sys.exit(1)

def run_live_trading(args):
    """Run live trading."""
    logger = logging.getLogger(__name__)
    logger.warning("Starting live trading - real money at risk!")
    
    if not args.mt5_login or not args.mt5_password or not args.mt5_server:
        logger.error("MT5 credentials required for live trading")
        sys.exit(1)
    
    try:
        # Get strategy parameters from config
        strategy_config = config.strategies.get(args.strategy, {})
        
        # Create strategy
        strategy = get_strategy(args.strategy, timeframe=args.timeframe, **strategy_config)
        
        # Create live trading engine
        live_config = config.live_trading
        engine = LiveTradingEngine(
            login=args.mt5_login,
            password=args.mt5_password,
            server=args.mt5_server,
            symbol=args.symbol,
            risk_per_trade=args.risk_per_trade,
            max_positions=args.max_positions,
            max_daily_loss=live_config.get('max_daily_loss', 0.05)
        )
        
        # Connect to MT5
        if not engine.connect():
            logger.error("Failed to connect to MT5")
            sys.exit(1)
        
        # Start live trading
        if engine.start_trading(strategy, args.timeframe):
            logger.info("Live trading started successfully")
            print("Live trading is running. Press Ctrl+C to stop.")
            
            try:
                while True:
                    # Display status periodically
                    import time
                    time.sleep(60)  # Update every minute
                    status = engine.get_trading_status()
                    print(f"Balance: ${status['account_balance']:,.2f} | "
                          f"Equity: ${status['account_equity']:,.2f} | "
                          f"Daily P&L: ${status['daily_pnl']:,.2f} | "
                          f"Positions: {status['positions_count']}")
                    
            except KeyboardInterrupt:
                logger.info("Stopping live trading...")
                engine.stop_trading()
                engine.disconnect()
        else:
            logger.error("Failed to start live trading")
            engine.disconnect()
            
    except Exception as e:
        logger.error(f"Live trading failed: {e}")
        sys.exit(1)

def run_prop_firm_challenge(args):
    """Run prop firm challenge simulation."""
    logger = logging.getLogger(__name__)
    logger.info(f"Starting prop firm challenge: {args.challenge}")
    
    try:
        # Get challenge configuration
        challenge = get_prop_firm_challenge(args.challenge)
        
        # Load data
        data_loader = DataLoader()
        
        end_date = datetime.now() if not args.end_date else datetime.strptime(args.end_date, '%Y-%m-%d')
        start_date = end_date - timedelta(days=args.days) if not args.start_date else datetime.strptime(args.start_date, '%Y-%m-%d')
        
        data = data_loader.get_historical_data(
            symbol=args.symbol,
            timeframe=args.timeframe,
            start_date=start_date,
            end_date=end_date,
            source=args.data_source
        )
        
        if data.empty:
            logger.error("No data available for the specified period")
            return
        
        # Get strategy parameters from config
        strategy_config = config.strategies.get(args.strategy, {})
        
        # Create strategy
        strategy = get_strategy(args.strategy, timeframe=args.timeframe, **strategy_config)
        
        # Run backtest with challenge parameters
        engine = BacktestEngine(
            initial_balance=challenge.account_size,
            commission=0.0001,
            risk_per_trade=config.prop_firms.get('risk_per_trade', 0.015)
        )
        
        results = engine.run_backtest(strategy, data, start_date, end_date)
        
        # Create prop firm rules engine
        prop_engine = PropFirmRulesEngine(challenge)
        
        # Process trades through prop firm rules
        for trade in results['trades']:
            trade_date = datetime.fromisoformat(trade['exit_time']).date()
            daily_trades = [t for t in results['trades'] 
                           if datetime.fromisoformat(t['exit_time']).date() == trade_date]
            
            prop_engine.update_daily_performance(
                date=datetime.fromisoformat(trade['exit_time']),
                trades=daily_trades,
                current_balance=results['final_balance'],
                starting_balance=challenge.account_size
            )
        
        # Generate and display report
        report = prop_engine.generate_report()
        print_prop_firm_results(report, results)
        
    except Exception as e:
        logger.error(f"Prop firm challenge failed: {e}")
        sys.exit(1)

def run_dashboard():
    """Launch the Streamlit dashboard."""
    import subprocess
    import sys
    
    dashboard_config = config.dashboard
    host = dashboard_config.get('host', 'localhost')
    port = dashboard_config.get('port', 8501)
    
    dashboard_path = os.path.join(os.path.dirname(__file__), 'dashboard', 'app.py')
    
    cmd = [
        sys.executable, '-m', 'streamlit', 'run', dashboard_path,
        '--server.address', host,
        '--server.port', str(port),
        '--theme.base', dashboard_config.get('theme', 'light')
    ]
    
    print(f"Starting dashboard at http://{host}:{port}")
    subprocess.run(cmd)

def run_metaapi_trading(args):
    """Run live trading with MetaAPI."""
    import asyncio
    
    logger = logging.getLogger(__name__)
    logger.info(f"Starting MetaAPI live trading with {args.strategy}")
    
    try:
        # Get strategy
        strategy_class = get_strategy(args.strategy)
        
        # Set up MetaAPI credentials
        metaapi_token = args.token or os.getenv('METAAPI_TOKEN')
        account_id = args.account_id or os.getenv('METAAPI_ACCOUNT_ID')
        
        if not metaapi_token or not account_id:
            logger.error("MetaAPI credentials not found. Please provide --token and --account-id or set environment variables.")
            sys.exit(1)
        
        # Set environment variables if provided via args
        if args.token:
            os.environ['METAAPI_TOKEN'] = args.token
        if args.account_id:
            os.environ['METAAPI_ACCOUNT_ID'] = args.account_id
        
        # Create configuration
        trading_config = {
            'symbol': args.symbol,
            'timeframe': args.timeframe,
            'position_size': args.position_size,
            'max_positions': args.max_positions,
            'prop_firm': args.prop_firm,
            'close_positions_on_stop': True
        }
        
        # Create and run trading engine
        engine = LiveTradingEngineMetaAPI(strategy_class, trading_config)
        
        print(f"Starting MetaAPI live trading...")
        print(f"Strategy: {args.strategy}")
        print(f"Symbol: {args.symbol}")
        print(f"Timeframe: {args.timeframe}")
        print(f"Position Size: {args.position_size}")
        print(f"Max Positions: {args.max_positions}")
        if args.prop_firm:
            print(f"Prop Firm Rules: {args.prop_firm}")
        print("\nPress Ctrl+C to stop trading...")
        
        # Run the trading engine
        asyncio.run(engine.start_trading())
        
    except KeyboardInterrupt:
        logger.info("Trading stopped by user")
    except Exception as e:
        logger.error(f"MetaAPI trading failed: {e}")
        sys.exit(1)

def run_live_dashboard():
    """Launch the live trading dashboard."""
    import subprocess
    import sys
    
    dashboard_path = os.path.join(os.path.dirname(__file__), 'dashboard', 'live_trading_dashboard.py')
    
    cmd = [
        sys.executable, '-m', 'streamlit', 'run', dashboard_path,
        '--server.address', 'localhost',
        '--server.port', '8502',
        '--theme.base', 'dark'
    ]
    
    print("Starting live trading dashboard at http://localhost:8502")
    subprocess.run(cmd)

def print_backtest_results(results):
    """Print backtest results to console."""
    print("\n" + "="*60)
    print("BACKTEST RESULTS")
    print("="*60)
    print(f"Strategy: {results['strategy']}")
    print(f"Period: {results['start_date']} to {results['end_date']}")
    print(f"Duration: {results['duration_days']} days")
    print("-"*60)
    print(f"Initial Balance: ${results['initial_balance']:,.2f}")
    print(f"Final Balance: ${results['final_balance']:,.2f}")
    print(f"Total Return: ${results['total_return']:,.2f} ({results['total_return_pct']:.2f}%)")
    print(f"Max Drawdown: {results['max_drawdown']:.2f}%")
    print(f"Sharpe Ratio: {results['sharpe_ratio']:.2f}")
    print("-"*60)
    print(f"Total Trades: {results['total_trades']}")
    print(f"Winning Trades: {results['winning_trades']}")
    print(f"Losing Trades: {results['losing_trades']}")
    print(f"Win Rate: {results['win_rate']:.1f}%")
    print(f"Profit Factor: {results['profit_factor']:.2f}")
    print(f"Average Trade: ${results['avg_trade']:.2f}")
    print(f"Largest Win: ${results['largest_win']:.2f}")
    print(f"Largest Loss: ${results['largest_loss']:.2f}")
    print("="*60)

def print_paper_trading_results(status, performance):
    """Print paper trading results."""
    print("\n" + "="*60)
    print("PAPER TRADING RESULTS")
    print("="*60)
    print(f"Final Balance: ${status['current_balance']:,.2f}")
    print(f"Final Equity: ${status['current_equity']:,.2f}")
    print(f"Total Return: ${status['total_return']:,.2f} ({status['total_return_pct']:.2f}%)")
    print(f"Max Drawdown: {status['max_drawdown']:.2f}%")
    print("-"*60)
    if performance:
        print(f"Total Trades: {performance['total_trades']}")
        print(f"Win Rate: {performance['win_rate']:.1f}%")
        print(f"Profit Factor: {performance['profit_factor']:.2f}")
        print(f"Average Trade Duration: {performance['avg_trade_duration']:.1f} hours")
    print("="*60)

def print_prop_firm_results(report, backtest_results):
    """Print prop firm challenge results."""
    print("\n" + "="*60)
    print("PROP FIRM CHALLENGE RESULTS")
    print("="*60)
    print(f"Challenge: {report['challenge_info']['firm']}")
    print(f"Account Size: ${report['challenge_info']['account_size']:,.0f}")
    print(f"Status: {report['status']['status']}")
    print("-"*60)
    print(f"Profit Target Progress: {report['status']['profit_target_progress']:.1f}%")
    print(f"Days Traded: {report['status']['days_traded']}")
    print(f"Total Violations: {report['status']['total_violations']}")
    print(f"Critical Violations: {report['status']['critical_violations']}")
    print("-"*60)
    
    # Rules status
    for rule_name, rule_info in report['status']['rules_status'].items():
        status_symbol = "✅" if rule_info['status'] in ['OK', 'ACHIEVED', 'MET'] else "❌"
        print(f"{status_symbol} {rule_name.replace('_', ' ').title()}: {rule_info['status']}")
    
    print("-"*60)
    
    # Recommendations
    if report.get('recommendations'):
        print("RECOMMENDATIONS:")
        for rec in report['recommendations']:
            print(f"• {rec}")
    
    print("="*60)

def save_backtest_results(results, strategy, symbol, timeframe):
    """Save backtest results to file."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"backtest_{strategy}_{symbol}_{timeframe}_{timestamp}.json"
    
    os.makedirs('results', exist_ok=True)
    filepath = os.path.join('results', filename)
    
    import json
    with open(filepath, 'w') as f:
        # Convert datetime objects to strings for JSON serialization
        json_results = {}
        for key, value in results.items():
            if isinstance(value, datetime):
                json_results[key] = value.isoformat()
            else:
                json_results[key] = value
        
        json.dump(json_results, f, indent=2, default=str)
    
    print(f"Results saved to: {filepath}")

def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Gold Trading Bot - Prop Firm Challenge Optimizer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run backtest
  python main.py backtest --strategy ICC_Strategy --symbol XAUUSD --timeframe 5m --days 30

  # Start paper trading
  python main.py paper --strategy Gold_Scalper --symbol XAUUSD --timeframe 1m

  # Run prop firm challenge
  python main.py prop --challenge FTMO_100K --strategy EMA_Breakout --days 30

  # Launch dashboard
  python main.py dashboard
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Backtest command
    backtest_parser = subparsers.add_parser('backtest', help='Run strategy backtest')
    backtest_parser.add_argument('--strategy', required=True, choices=list_strategies(), help='Trading strategy')
    backtest_parser.add_argument('--symbol', default='XAUUSD', help='Trading symbol')
    backtest_parser.add_argument('--timeframe', default='5m', choices=['1m', '5m', '15m', '30m', '1h', '4h', '1d'], help='Timeframe')
    backtest_parser.add_argument('--days', type=int, default=30, help='Number of days to backtest')
    backtest_parser.add_argument('--start-date', help='Start date (YYYY-MM-DD)')
    backtest_parser.add_argument('--end-date', help='End date (YYYY-MM-DD)')
    backtest_parser.add_argument('--balance', type=float, default=100000, help='Initial balance')
    backtest_parser.add_argument('--risk-per-trade', type=float, default=0.02, help='Risk per trade (0.02 = 2%)')
    backtest_parser.add_argument('--data-source', default='yahoo', choices=['yahoo', 'mt5'], help='Data source')
    backtest_parser.add_argument('--save-results', action='store_true', help='Save results to file')
    
    # Paper trading command
    paper_parser = subparsers.add_parser('paper', help='Start paper trading')
    paper_parser.add_argument('--strategy', required=True, choices=list_strategies(), help='Trading strategy')
    paper_parser.add_argument('--symbol', default='XAUUSD', help='Trading symbol')
    paper_parser.add_argument('--timeframe', default='5m', choices=['1m', '5m', '15m', '30m', '1h', '4h', '1d'], help='Timeframe')
    paper_parser.add_argument('--balance', type=float, default=100000, help='Initial balance')
    paper_parser.add_argument('--risk-per-trade', type=float, default=0.02, help='Risk per trade')
    paper_parser.add_argument('--max-positions', type=int, default=1, help='Maximum positions')
    paper_parser.add_argument('--data-source', default='yahoo', choices=['yahoo', 'mt5'], help='Data source')
    
    # Live trading command
    live_parser = subparsers.add_parser('live', help='Start live trading')
    live_parser.add_argument('--strategy', required=True, choices=list_strategies(), help='Trading strategy')
    live_parser.add_argument('--symbol', default='XAUUSD', help='Trading symbol')
    live_parser.add_argument('--timeframe', default='5m', choices=['1m', '5m', '15m', '30m', '1h', '4h', '1d'], help='Timeframe')
    live_parser.add_argument('--risk-per-trade', type=float, default=0.01, help='Risk per trade')
    live_parser.add_argument('--max-positions', type=int, default=1, help='Maximum positions')
    live_parser.add_argument('--mt5-login', type=int, help='MT5 login')
    live_parser.add_argument('--mt5-password', help='MT5 password')
    live_parser.add_argument('--mt5-server', help='MT5 server')
    
    # MetaAPI live trading command
    metaapi_parser = subparsers.add_parser('metaapi', help='Start live trading with MetaAPI')
    metaapi_parser.add_argument('--strategy', required=True, choices=list_strategies(), help='Trading strategy')
    metaapi_parser.add_argument('--symbol', default='XAUUSD', help='Trading symbol')
    metaapi_parser.add_argument('--timeframe', default='5m', choices=['1m', '5m', '15m', '30m', '1h', '4h', '1d'], help='Timeframe')
    metaapi_parser.add_argument('--position-size', type=float, default=0.01, help='Position size')
    metaapi_parser.add_argument('--max-positions', type=int, default=3, help='Maximum positions')
    metaapi_parser.add_argument('--prop-firm', choices=['FTMO', 'MFF', 'TFF'], help='Prop firm rules')
    metaapi_parser.add_argument('--token', help='MetaAPI token (or use METAAPI_TOKEN env var)')
    metaapi_parser.add_argument('--account-id', help='MetaAPI account ID (or use METAAPI_ACCOUNT_ID env var)')
    
    # Live dashboard command
    dashboard_live_parser = subparsers.add_parser('dashboard-live', help='Launch live trading dashboard')
    
    # Prop firm challenge command
    prop_parser = subparsers.add_parser('prop', help='Run prop firm challenge')
    prop_parser.add_argument('--challenge', required=True, help='Prop firm challenge name')
    prop_parser.add_argument('--strategy', required=True, choices=list_strategies(), help='Trading strategy')
    prop_parser.add_argument('--symbol', default='XAUUSD', help='Trading symbol')
    prop_parser.add_argument('--timeframe', default='5m', choices=['1m', '5m', '15m', '30m', '1h', '4h', '1d'], help='Timeframe')
    prop_parser.add_argument('--days', type=int, default=30, help='Number of days to test')
    prop_parser.add_argument('--start-date', help='Start date (YYYY-MM-DD)')
    prop_parser.add_argument('--end-date', help='End date (YYYY-MM-DD)')
    prop_parser.add_argument('--data-source', default='yahoo', choices=['yahoo', 'mt5'], help='Data source')
    
    # Dashboard command
    subparsers.add_parser('dashboard', help='Launch web dashboard')
    
    # List strategies command
    subparsers.add_parser('list-strategies', help='List available strategies')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Setup logging
    setup_logging()
    
    # Execute command
    if args.command == 'backtest':
        run_backtest(args)
    elif args.command == 'paper':
        run_paper_trading(args)
    elif args.command == 'live':
        run_live_trading(args)
    elif args.command == 'metaapi':
        run_metaapi_trading(args)
    elif args.command == 'dashboard-live':
        run_live_dashboard()
    elif args.command == 'prop':
        run_prop_firm_challenge(args)
    elif args.command == 'dashboard':
        run_dashboard()
    elif args.command == 'list-strategies':
        print("Available strategies:")
        for strategy in list_strategies():
            print(f"  - {strategy}")

if __name__ == "__main__":
    main()
