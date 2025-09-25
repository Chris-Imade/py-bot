import MetaTrader5 as mt5
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import time
import threading
import logging
from dataclasses import dataclass
from strategies.base_strategy import BaseStrategy, TradingSignal, SignalType
from .data_loader import DataLoader

logger = logging.getLogger(__name__)

@dataclass
class LivePosition:
    """Represents a live trading position."""
    ticket: int
    symbol: str
    side: str  # 'buy' or 'sell'
    volume: float
    open_price: float
    open_time: datetime
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    current_price: float = 0.0
    unrealized_pnl: float = 0.0
    strategy: str = ""

@dataclass
class LiveTrade:
    """Represents a completed live trade."""
    ticket: int
    symbol: str
    side: str
    volume: float
    open_price: float
    close_price: float
    open_time: datetime
    close_time: datetime
    pnl: float
    commission: float
    swap: float
    strategy: str = ""

class LiveTradingEngine:
    """
    Live trading engine for executing strategies with MetaTrader 5.
    Handles real-time data, order execution, position management, and risk control.
    """
    
    def __init__(self, 
                 login: int,
                 password: str,
                 server: str,
                 symbol: str = "XAUUSD",
                 risk_per_trade: float = 0.02,
                 max_positions: int = 1,
                 max_daily_loss: float = 0.05):
        
        self.login = login
        self.password = password
        self.server = server
        self.symbol = symbol
        self.risk_per_trade = risk_per_trade
        self.max_positions = max_positions
        self.max_daily_loss = max_daily_loss
        
        # Trading state
        self.is_connected = False
        self.is_trading = False
        self.positions = []
        self.completed_trades = []
        self.daily_pnl = 0.0
        self.account_balance = 0.0
        self.account_equity = 0.0
        
        # Data and strategy
        self.data_loader = DataLoader()
        self.current_strategy = None
        self.last_signal_time = None
        
        # Threading
        self.trading_thread = None
        self.stop_trading_event = threading.Event()
        
        # Risk management
        self.daily_start_balance = 0.0
        self.max_daily_loss_amount = 0.0
        
    def connect(self) -> bool:
        """Connect to MetaTrader 5."""
        try:
            if not mt5.initialize():
                logger.error("MT5 initialization failed")
                return False
            
            if not mt5.login(self.login, self.password, self.server):
                logger.error(f"MT5 login failed: {mt5.last_error()}")
                return False
            
            # Initialize data loader
            self.data_loader.initialize_mt5(self.login, self.password, self.server)
            
            # Get account info
            account_info = mt5.account_info()
            if account_info is None:
                logger.error("Failed to get account info")
                return False
            
            self.account_balance = account_info.balance
            self.account_equity = account_info.equity
            self.daily_start_balance = self.account_balance
            self.max_daily_loss_amount = self.account_balance * self.max_daily_loss
            
            self.is_connected = True
            logger.info(f"Connected to MT5. Account: {account_info.login}, Balance: {self.account_balance}")
            
            return True
            
        except Exception as e:
            logger.error(f"Connection error: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from MetaTrader 5."""
        self.stop_trading()
        if self.is_connected:
            mt5.shutdown()
            self.data_loader.cleanup()
            self.is_connected = False
            logger.info("Disconnected from MT5")
    
    def start_trading(self, strategy: BaseStrategy, timeframe: str = "1m"):
        """Start live trading with the given strategy."""
        if not self.is_connected:
            logger.error("Not connected to MT5")
            return False
        
        if self.is_trading:
            logger.warning("Trading already active")
            return False
        
        self.current_strategy = strategy
        self.current_strategy.timeframe = timeframe
        self.is_trading = True
        self.stop_trading_event.clear()
        
        # Start trading thread
        self.trading_thread = threading.Thread(target=self._trading_loop, daemon=True)
        self.trading_thread.start()
        
        logger.info(f"Started live trading with {strategy.name} on {timeframe}")
        return True
    
    def stop_trading(self):
        """Stop live trading."""
        if self.is_trading:
            self.is_trading = False
            self.stop_trading_event.set()
            
            if self.trading_thread and self.trading_thread.is_alive():
                self.trading_thread.join(timeout=10)
            
            logger.info("Stopped live trading")
    
    def _trading_loop(self):
        """Main trading loop."""
        logger.info("Trading loop started")
        
        while self.is_trading and not self.stop_trading_event.is_set():
            try:
                # Update account info
                self._update_account_info()
                
                # Check daily loss limit
                if self._check_daily_loss_limit():
                    logger.critical("Daily loss limit reached. Stopping trading.")
                    self.stop_trading()
                    break
                
                # Update positions
                self._update_positions()
                
                # Get latest market data
                market_data = self._get_market_data()
                if market_data.empty:
                    time.sleep(1)
                    continue
                
                # Initialize strategy if not done
                if not self.current_strategy.is_initialized:
                    self.current_strategy.initialize(market_data)
                
                # Generate signals
                signals = self.current_strategy.generate_signals(market_data)
                
                # Process signals
                for signal in signals:
                    if self._should_process_signal(signal):
                        self._process_signal(signal)
                
                # Sleep before next iteration
                time.sleep(1)  # 1 second interval
                
            except Exception as e:
                logger.error(f"Error in trading loop: {e}")
                time.sleep(5)  # Wait before retrying
        
        logger.info("Trading loop ended")
    
    def _update_account_info(self):
        """Update account information."""
        try:
            account_info = mt5.account_info()
            if account_info:
                self.account_balance = account_info.balance
                self.account_equity = account_info.equity
                self.daily_pnl = self.account_balance - self.daily_start_balance
        except Exception as e:
            logger.error(f"Error updating account info: {e}")
    
    def _check_daily_loss_limit(self) -> bool:
        """Check if daily loss limit is reached."""
        return self.daily_pnl < -self.max_daily_loss_amount
    
    def _get_market_data(self) -> pd.DataFrame:
        """Get latest market data."""
        try:
            # Get recent bars for strategy analysis
            data = self.data_loader.get_historical_data(
                symbol=self.symbol,
                timeframe=self.current_strategy.timeframe,
                count=500,  # Get enough data for indicators
                source="mt5"
            )
            return data
        except Exception as e:
            logger.error(f"Error getting market data: {e}")
            return pd.DataFrame()
    
    def _update_positions(self):
        """Update current positions."""
        try:
            mt5_positions = mt5.positions_get(symbol=self.symbol)
            if mt5_positions is None:
                mt5_positions = []
            
            # Update position list
            self.positions = []
            for pos in mt5_positions:
                live_pos = LivePosition(
                    ticket=pos.ticket,
                    symbol=pos.symbol,
                    side='buy' if pos.type == mt5.ORDER_TYPE_BUY else 'sell',
                    volume=pos.volume,
                    open_price=pos.price_open,
                    open_time=datetime.fromtimestamp(pos.time),
                    stop_loss=pos.sl if pos.sl > 0 else None,
                    take_profit=pos.tp if pos.tp > 0 else None,
                    current_price=pos.price_current,
                    unrealized_pnl=pos.profit,
                    strategy=self.current_strategy.name if self.current_strategy else ""
                )
                self.positions.append(live_pos)
                
        except Exception as e:
            logger.error(f"Error updating positions: {e}")
    
    def _should_process_signal(self, signal: TradingSignal) -> bool:
        """Check if signal should be processed."""
        # Avoid duplicate signals
        if (self.last_signal_time and 
            signal.timestamp == self.last_signal_time):
            return False
        
        # Check position limits
        if (signal.signal_type in [SignalType.BUY, SignalType.SELL] and 
            len(self.positions) >= self.max_positions):
            return False
        
        # Check daily loss limit
        if self._check_daily_loss_limit():
            return False
        
        return True
    
    def _process_signal(self, signal: TradingSignal):
        """Process a trading signal."""
        try:
            if signal.signal_type == SignalType.BUY:
                self._open_buy_position(signal)
            elif signal.signal_type == SignalType.SELL:
                self._open_sell_position(signal)
            elif signal.signal_type == SignalType.CLOSE_LONG:
                self._close_long_positions()
            elif signal.signal_type == SignalType.CLOSE_SHORT:
                self._close_short_positions()
            
            self.last_signal_time = signal.timestamp
            
        except Exception as e:
            logger.error(f"Error processing signal: {e}")
    
    def _open_buy_position(self, signal: TradingSignal):
        """Open a buy position."""
        try:
            # Calculate position size
            volume = self._calculate_position_size(signal)
            
            # Prepare order request
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": self.symbol,
                "volume": volume,
                "type": mt5.ORDER_TYPE_BUY,
                "price": mt5.symbol_info_tick(self.symbol).ask,
                "sl": signal.stop_loss if signal.stop_loss else 0,
                "tp": signal.take_profit if signal.take_profit else 0,
                "deviation": 20,
                "magic": 12345,
                "comment": f"Buy {self.current_strategy.name}",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            # Send order
            result = mt5.order_send(request)
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Buy order failed: {result.retcode} - {result.comment}")
            else:
                logger.info(f"Buy order successful: Ticket {result.order}, Volume {volume}")
                
        except Exception as e:
            logger.error(f"Error opening buy position: {e}")
    
    def _open_sell_position(self, signal: TradingSignal):
        """Open a sell position."""
        try:
            # Calculate position size
            volume = self._calculate_position_size(signal)
            
            # Prepare order request
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": self.symbol,
                "volume": volume,
                "type": mt5.ORDER_TYPE_SELL,
                "price": mt5.symbol_info_tick(self.symbol).bid,
                "sl": signal.stop_loss if signal.stop_loss else 0,
                "tp": signal.take_profit if signal.take_profit else 0,
                "deviation": 20,
                "magic": 12345,
                "comment": f"Sell {self.current_strategy.name}",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            # Send order
            result = mt5.order_send(request)
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Sell order failed: {result.retcode} - {result.comment}")
            else:
                logger.info(f"Sell order successful: Ticket {result.order}, Volume {volume}")
                
        except Exception as e:
            logger.error(f"Error opening sell position: {e}")
    
    def _close_long_positions(self):
        """Close all long positions."""
        long_positions = [pos for pos in self.positions if pos.side == 'buy']
        for position in long_positions:
            self._close_position(position)
    
    def _close_short_positions(self):
        """Close all short positions."""
        short_positions = [pos for pos in self.positions if pos.side == 'sell']
        for position in short_positions:
            self._close_position(position)
    
    def _close_position(self, position: LivePosition):
        """Close a specific position."""
        try:
            # Prepare close request
            close_type = mt5.ORDER_TYPE_SELL if position.side == 'buy' else mt5.ORDER_TYPE_BUY
            close_price = mt5.symbol_info_tick(self.symbol).bid if position.side == 'buy' else mt5.symbol_info_tick(self.symbol).ask
            
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": self.symbol,
                "volume": position.volume,
                "type": close_type,
                "position": position.ticket,
                "price": close_price,
                "deviation": 20,
                "magic": 12345,
                "comment": f"Close {self.current_strategy.name}",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            
            # Send close order
            result = mt5.order_send(request)
            
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(f"Close order failed: {result.retcode} - {result.comment}")
            else:
                logger.info(f"Position closed: Ticket {position.ticket}")
                
        except Exception as e:
            logger.error(f"Error closing position: {e}")
    
    def _calculate_position_size(self, signal: TradingSignal) -> float:
        """Calculate position size based on risk management."""
        try:
            # Use strategy's position sizing if available
            if self.current_strategy:
                volume = self.current_strategy.calculate_position_size(
                    self.account_balance, 
                    self.risk_per_trade
                )
            else:
                # Default position sizing
                risk_amount = self.account_balance * self.risk_per_trade
                
                if signal.stop_loss:
                    stop_distance = abs(signal.price - signal.stop_loss)
                    tick_value = mt5.symbol_info(self.symbol).trade_tick_value
                    tick_size = mt5.symbol_info(self.symbol).trade_tick_size
                    
                    pip_value = tick_value / tick_size
                    stop_distance_pips = stop_distance / tick_size
                    
                    volume = risk_amount / (stop_distance_pips * pip_value)
                else:
                    volume = 0.01  # Minimum volume
            
            # Ensure volume is within limits
            symbol_info = mt5.symbol_info(self.symbol)
            min_volume = symbol_info.volume_min
            max_volume = symbol_info.volume_max
            volume_step = symbol_info.volume_step
            
            # Round to valid step
            volume = round(volume / volume_step) * volume_step
            
            # Apply limits
            volume = max(min_volume, min(volume, max_volume))
            
            return volume
            
        except Exception as e:
            logger.error(f"Error calculating position size: {e}")
            return 0.01  # Return minimum volume on error
    
    def get_trading_status(self) -> Dict:
        """Get current trading status."""
        return {
            'is_connected': self.is_connected,
            'is_trading': self.is_trading,
            'account_balance': self.account_balance,
            'account_equity': self.account_equity,
            'daily_pnl': self.daily_pnl,
            'positions_count': len(self.positions),
            'positions': [self._position_to_dict(pos) for pos in self.positions],
            'strategy': self.current_strategy.name if self.current_strategy else None,
            'symbol': self.symbol,
            'max_daily_loss_amount': self.max_daily_loss_amount,
            'daily_loss_used_pct': abs(self.daily_pnl / self.max_daily_loss_amount * 100) if self.max_daily_loss_amount > 0 else 0
        }
    
    def _position_to_dict(self, position: LivePosition) -> Dict:
        """Convert position to dictionary."""
        return {
            'ticket': position.ticket,
            'symbol': position.symbol,
            'side': position.side,
            'volume': position.volume,
            'open_price': position.open_price,
            'current_price': position.current_price,
            'unrealized_pnl': position.unrealized_pnl,
            'open_time': position.open_time.isoformat(),
            'stop_loss': position.stop_loss,
            'take_profit': position.take_profit,
            'strategy': position.strategy
        }
    
    def get_trade_history(self, days: int = 7) -> List[Dict]:
        """Get trade history from MT5."""
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)
            
            # Get deals (completed trades)
            deals = mt5.history_deals_get(start_date, end_date)
            if deals is None:
                return []
            
            trade_history = []
            for deal in deals:
                if deal.symbol == self.symbol:
                    trade_dict = {
                        'ticket': deal.ticket,
                        'order': deal.order,
                        'time': datetime.fromtimestamp(deal.time).isoformat(),
                        'type': 'buy' if deal.type == mt5.DEAL_TYPE_BUY else 'sell',
                        'volume': deal.volume,
                        'price': deal.price,
                        'commission': deal.commission,
                        'swap': deal.swap,
                        'profit': deal.profit,
                        'symbol': deal.symbol,
                        'comment': deal.comment
                    }
                    trade_history.append(trade_dict)
            
            return trade_history
            
        except Exception as e:
            logger.error(f"Error getting trade history: {e}")
            return []
    
    def emergency_close_all(self):
        """Emergency close all positions."""
        logger.warning("Emergency close all positions initiated")
        
        try:
            positions = mt5.positions_get(symbol=self.symbol)
            if positions:
                for position in positions:
                    live_pos = LivePosition(
                        ticket=position.ticket,
                        symbol=position.symbol,
                        side='buy' if position.type == mt5.ORDER_TYPE_BUY else 'sell',
                        volume=position.volume,
                        open_price=position.price_open,
                        open_time=datetime.fromtimestamp(position.time)
                    )
                    self._close_position(live_pos)
                    
            logger.info("Emergency close completed")
            
        except Exception as e:
            logger.error(f"Error in emergency close: {e}")
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()
