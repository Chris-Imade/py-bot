"""
Live Trading Engine using MetaAPI
Handles real-time trading operations with live chart visualization
"""

import asyncio
import logging
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import os
from dotenv import load_dotenv

from .metaapi_manager import MetaAPIManager, TradeOrder
from .live_chart import LiveChart
from .analytics import PerformanceAnalytics
from .prop_firm_rules import PropFirmRules

# Load environment variables
load_dotenv()

class LiveTradingEngineMetaAPI:
    """Live trading engine using MetaAPI for MT5 connectivity"""
    
    def __init__(self, strategy_class, config: Dict[str, Any]):
        """
        Initialize live trading engine
        
        Args:
            strategy_class: Trading strategy class
            config: Configuration dictionary
        """
        self.strategy_class = strategy_class
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # MetaAPI configuration
        self.metaapi_token = os.getenv('METAAPI_TOKEN')
        self.account_id = os.getenv('METAAPI_ACCOUNT_ID')
        
        if not self.metaapi_token or not self.account_id:
            raise ValueError("MetaAPI credentials not found in environment variables")
        
        # Initialize components
        self.metaapi = MetaAPIManager(self.metaapi_token, self.account_id)
        self.chart = LiveChart(
            symbol=config.get('symbol', 'XAUUSD'),
            timeframe=config.get('timeframe', '5m')
        )
        self.analytics = PerformanceAnalytics()
        
        # Initialize prop firm rules if specified
        self.prop_firm = None
        if config.get('prop_firm'):
            self.prop_firm = PropFirmRules(config['prop_firm'])
        
        # Trading state
        self.is_running = False
        self.strategy = None
        self.positions = []
        self.trades_history = []
        self.account_snapshots = []
        
        # Performance tracking
        self.total_trades = 0
        self.winning_trades = 0
        self.total_profit = 0.0
        
    async def initialize(self) -> bool:
        """Initialize the trading engine"""
        try:
            self.logger.info("Initializing MetaAPI Live Trading Engine...")
            
            # Connect to MetaAPI
            if not await self.metaapi.connect():
                self.logger.error("Failed to connect to MetaAPI")
                return False
            
            # Get account info
            account_info = await self.metaapi.get_account_info()
            self.logger.info(f"Connected to account: {account_info.get('name', 'Unknown')}")
            self.logger.info(f"Account type: {account_info.get('account_type', 'Unknown')}")
            self.logger.info(f"Balance: {account_info.get('balance', 0)} {account_info.get('currency', 'USD')}")
            
            # Initialize strategy
            self.strategy = self.strategy_class(self.config)
            
            # Store initial account snapshot
            self.account_snapshots.append({
                'timestamp': datetime.now(),
                'balance': account_info.get('balance', 0),
                'equity': account_info.get('equity', 0),
                'margin': account_info.get('margin', 0),
                'free_margin': account_info.get('free_margin', 0)
            })
            
            self.logger.info("Live trading engine initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize trading engine: {str(e)}")
            return False
    
    async def start_trading(self):
        """Start the live trading loop"""
        if not await self.initialize():
            return
        
        self.is_running = True
        self.logger.info("Starting live trading...")
        
        try:
            while self.is_running:
                await self._trading_cycle()
                await asyncio.sleep(30)  # Wait 30 seconds between cycles
                
        except Exception as e:
            self.logger.error(f"Error in trading loop: {str(e)}")
        finally:
            await self.stop_trading()
    
    async def stop_trading(self):
        """Stop trading and cleanup"""
        self.is_running = False
        self.logger.info("Stopping live trading...")
        
        try:
            # Close all open positions if configured to do so
            if self.config.get('close_positions_on_stop', False):
                await self._close_all_positions()
            
            # Disconnect from MetaAPI
            await self.metaapi.disconnect()
            
            self.logger.info("Live trading stopped")
            
        except Exception as e:
            self.logger.error(f"Error stopping trading: {str(e)}")
    
    async def _trading_cycle(self):
        """Execute one trading cycle"""
        try:
            # Get current market data
            symbol = self.config.get('symbol', 'XAUUSD')
            timeframe = self.config.get('timeframe', '5m')
            
            # Get historical data for strategy analysis
            end_time = datetime.now()
            start_time = end_time - timedelta(days=7)  # Get last 7 days
            
            data = await self.metaapi.get_historical_data(symbol, timeframe, start_time, end_time)
            
            if data.empty:
                self.logger.warning("No market data received")
                return
            
            # Update chart data
            self.chart.update_chart_data(data)
            
            # Get current price
            current_price = await self.metaapi.get_symbol_price(symbol)
            
            # Check if market is open
            if not self.metaapi.is_market_open(symbol):
                self.logger.info("Market is closed")
                return
            
            # Update positions
            await self._update_positions()
            
            # Check prop firm rules if applicable
            if self.prop_firm:
                account_info = await self.metaapi.get_account_info()
                if not self.prop_firm.check_daily_loss_limit(account_info.get('equity', 0)):
                    self.logger.warning("Daily loss limit reached - stopping trading")
                    await self.stop_trading()
                    return
                
                if not self.prop_firm.check_max_drawdown(account_info.get('equity', 0)):
                    self.logger.warning("Maximum drawdown reached - stopping trading")
                    await self.stop_trading()
                    return
            
            # Generate trading signals
            signals = self.strategy.generate_signals(data)
            
            if signals:
                await self._process_signals(signals, current_price)
            
            # Update account snapshot
            await self._update_account_snapshot()
            
        except Exception as e:
            self.logger.error(f"Error in trading cycle: {str(e)}")
    
    async def _process_signals(self, signals: List[Dict], current_price: Dict):
        """Process trading signals"""
        for signal in signals:
            try:
                if signal['action'] == 'buy' or signal['action'] == 'sell':
                    await self._execute_trade(signal, current_price)
                elif signal['action'] == 'close':
                    await self._close_position_by_signal(signal)
                    
            except Exception as e:
                self.logger.error(f"Error processing signal: {str(e)}")
    
    async def _execute_trade(self, signal: Dict, current_price: Dict):
        """Execute a trade based on signal"""
        try:
            symbol = self.config.get('symbol', 'XAUUSD')
            volume = self.config.get('position_size', 0.01)
            
            # Calculate entry price
            if signal['action'] == 'buy':
                entry_price = current_price['ask']
            else:
                entry_price = current_price['bid']
            
            # Calculate stop loss and take profit
            stop_loss = signal.get('stop_loss')
            take_profit = signal.get('take_profit')
            
            # Create order
            order = TradeOrder(
                symbol=symbol,
                type=signal['action'],
                volume=volume,
                stop_loss=stop_loss,
                take_profit=take_profit,
                comment=f"Bot: {signal.get('reason', 'Signal')}"
            )
            
            # Place order
            result = await self.metaapi.place_market_order(order)
            
            if result['success']:
                self.logger.info(f"Trade executed: {signal['action']} {volume} {symbol} at {entry_price}")
                
                # Add trade marker to chart
                self.chart.add_trade_marker(
                    trade_type=signal['action'],
                    price=entry_price,
                    timestamp=datetime.now(),
                    volume=volume,
                    comment=signal.get('reason', '')
                )
                
                self.total_trades += 1
                
            else:
                self.logger.error(f"Failed to execute trade: {result.get('message', 'Unknown error')}")
                
        except Exception as e:
            self.logger.error(f"Error executing trade: {str(e)}")
    
    async def _close_position_by_signal(self, signal: Dict):
        """Close position based on signal"""
        try:
            position_id = signal.get('position_id')
            if position_id:
                result = await self.metaapi.close_position(position_id)
                if result['success']:
                    self.logger.info(f"Position closed: {position_id}")
                    
                    # Add exit marker to chart
                    current_price = await self.metaapi.get_symbol_price(self.config.get('symbol', 'XAUUSD'))
                    self.chart.add_trade_marker(
                        trade_type='exit',
                        price=current_price['bid'],
                        timestamp=datetime.now(),
                        comment='Signal close'
                    )
                    
        except Exception as e:
            self.logger.error(f"Error closing position: {str(e)}")
    
    async def _close_all_positions(self):
        """Close all open positions"""
        try:
            positions = await self.metaapi.get_positions()
            for position in positions:
                await self.metaapi.close_position(position.id)
                self.logger.info(f"Closed position: {position.id}")
                
        except Exception as e:
            self.logger.error(f"Error closing all positions: {str(e)}")
    
    async def _update_positions(self):
        """Update current positions"""
        try:
            self.positions = await self.metaapi.get_positions()
            
            # Check for closed positions and update trades history
            for position in self.positions:
                if position.profit != 0:  # Position has some profit/loss
                    # This is a simplified check - in reality, you'd track position lifecycle
                    pass
                    
        except Exception as e:
            self.logger.error(f"Error updating positions: {str(e)}")
    
    async def _update_account_snapshot(self):
        """Update account snapshot for performance tracking"""
        try:
            account_info = await self.metaapi.get_account_info()
            
            snapshot = {
                'timestamp': datetime.now(),
                'balance': account_info.get('balance', 0),
                'equity': account_info.get('equity', 0),
                'margin': account_info.get('margin', 0),
                'free_margin': account_info.get('free_margin', 0)
            }
            
            self.account_snapshots.append(snapshot)
            
            # Keep only last 1000 snapshots to manage memory
            if len(self.account_snapshots) > 1000:
                self.account_snapshots = self.account_snapshots[-1000:]
                
        except Exception as e:
            self.logger.error(f"Error updating account snapshot: {str(e)}")
    
    def get_current_status(self) -> Dict[str, Any]:
        """Get current trading status"""
        return {
            'is_running': self.is_running,
            'total_trades': self.total_trades,
            'winning_trades': self.winning_trades,
            'total_profit': self.total_profit,
            'open_positions': len(self.positions),
            'last_update': datetime.now().isoformat()
        }
    
    def get_chart_figure(self, include_indicators: bool = True):
        """Get current chart figure"""
        if self.chart.price_data.empty:
            return self.chart.create_candlestick_chart(pd.DataFrame())
        
        # Get trade entries and exits from chart markers
        entries = [m for m in self.chart.trade_markers if m['type'] in ['buy', 'sell']]
        exits = [m for m in self.chart.trade_markers if m['type'] == 'exit']
        
        fig = self.chart.create_candlestick_chart(
            self.chart.price_data,
            trade_entries=entries,
            trade_exits=exits
        )
        
        if include_indicators and hasattr(self.strategy, 'add_indicators_to_chart'):
            fig = self.strategy.add_indicators_to_chart(fig, self.chart.price_data)
        
        return fig
    
    def get_performance_chart(self):
        """Get performance chart"""
        return self.chart.create_performance_chart(
            self.trades_history,
            self.account_snapshots
        )
