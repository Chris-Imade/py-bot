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
class PaperPosition:
    """Represents a paper trading position."""
    id: str
    symbol: str
    side: str  # 'long' or 'short'
    volume: float
    entry_price: float
    entry_time: datetime
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    current_price: float = 0.0
    unrealized_pnl: float = 0.0
    strategy: str = ""

@dataclass
class PaperTrade:
    """Represents a completed paper trade."""
    id: str
    symbol: str
    side: str
    volume: float
    entry_price: float
    exit_price: float
    entry_time: datetime
    exit_time: datetime
    pnl: float
    pnl_pct: float
    commission: float
    strategy: str = ""
    exit_reason: str = ""

class PaperTradingEngine:
    """
    Paper trading engine for testing strategies with live data feeds
    without risking real money. Simulates realistic trading conditions
    including spreads, commissions, and slippage.
    """
    
    def __init__(self, 
                 initial_balance: float = 100000,
                 symbol: str = "XAUUSD",
                 commission: float = 0.0001,  # 0.01% per trade
                 spread_pips: float = 2.0,    # 2 pip spread
                 slippage_pips: float = 0.5,  # 0.5 pip slippage
                 risk_per_trade: float = 0.02,
                 max_positions: int = 1):
        
        self.initial_balance = initial_balance
        self.current_balance = initial_balance
        self.symbol = symbol
        self.commission = commission
        self.spread_pips = spread_pips
        self.slippage_pips = slippage_pips
        self.risk_per_trade = risk_per_trade
        self.max_positions = max_positions
        
        # Trading state
        self.is_trading = False
        self.positions = []
        self.completed_trades = []
        self.equity_curve = []
        self.daily_stats = {}
        
        # Data and strategy
        self.data_loader = DataLoader()
        self.current_strategy = None
        self.last_price_data = {}
        
        # Threading
        self.trading_thread = None
        self.stop_trading_event = threading.Event()
        
        # Performance tracking
        self.max_balance = initial_balance
        self.max_drawdown = 0.0
        self.current_drawdown = 0.0
        
        # Position ID counter
        self.position_counter = 0
        
    def start_paper_trading(self, strategy: BaseStrategy, timeframe: str = "1m", data_source: str = "yahoo"):
        """Start paper trading with live data feed."""
        if self.is_trading:
            logger.warning("Paper trading already active")
            return False
        
        self.current_strategy = strategy
        self.current_strategy.timeframe = timeframe
        self.data_source = data_source
        self.is_trading = True
        self.stop_trading_event.clear()
        
        # Initialize data loader
        if data_source == "mt5":
            # Note: This would require MT5 credentials for live data
            logger.warning("MT5 live data requires connection credentials")
        
        # Start trading thread
        self.trading_thread = threading.Thread(target=self._paper_trading_loop, daemon=True)
        self.trading_thread.start()
        
        logger.info(f"Started paper trading with {strategy.name} on {timeframe}")
        return True
    
    def stop_paper_trading(self):
        """Stop paper trading."""
        if self.is_trading:
            self.is_trading = False
            self.stop_trading_event.set()
            
            if self.trading_thread and self.trading_thread.is_alive():
                self.trading_thread.join(timeout=10)
            
            # Close all open positions
            self._close_all_positions("Trading stopped")
            
            logger.info("Stopped paper trading")
    
    def _paper_trading_loop(self):
        """Main paper trading loop."""
        logger.info("Paper trading loop started")
        
        while self.is_trading and not self.stop_trading_event.is_set():
            try:
                # Get latest market data
                market_data = self._get_live_market_data()
                if market_data.empty:
                    time.sleep(5)  # Wait before retrying
                    continue
                
                # Update current prices
                self._update_current_prices(market_data)
                
                # Update positions with current prices
                self._update_positions()
                
                # Check stop loss and take profit
                self._check_exit_conditions()
                
                # Initialize strategy if not done
                if not self.current_strategy.is_initialized:
                    # Get more historical data for strategy initialization
                    historical_data = self._get_historical_data_for_strategy()
                    if not historical_data.empty:
                        self.current_strategy.initialize(historical_data)
                
                # Generate signals if strategy is initialized
                if self.current_strategy.is_initialized:
                    # Combine historical and current data
                    full_data = self._prepare_strategy_data(market_data)
                    if not full_data.empty:
                        signals = self.current_strategy.generate_signals(full_data)
                        
                        # Process signals
                        for signal in signals:
                            if self._should_process_signal(signal):
                                self._process_signal(signal)
                
                # Update equity curve
                self._update_equity_curve()
                
                # Update daily statistics
                self._update_daily_stats()
                
                # Sleep before next iteration
                time.sleep(10)  # 10 second interval for paper trading
                
            except Exception as e:
                logger.error(f"Error in paper trading loop: {e}")
                time.sleep(30)  # Wait before retrying
        
        logger.info("Paper trading loop ended")
    
    def _get_live_market_data(self) -> pd.DataFrame:
        """Get live market data."""
        try:
            # Get recent data for current analysis
            end_date = datetime.now()
            start_date = end_date - timedelta(hours=1)  # Last hour of data
            
            data = self.data_loader.get_historical_data(
                symbol=self.symbol,
                timeframe=self.current_strategy.timeframe,
                start_date=start_date,
                end_date=end_date,
                source=self.data_source
            )
            
            return data
            
        except Exception as e:
            logger.error(f"Error getting live market data: {e}")
            return pd.DataFrame()
    
    def _get_historical_data_for_strategy(self) -> pd.DataFrame:
        """Get sufficient historical data for strategy initialization."""
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=30)  # 30 days of data
            
            data = self.data_loader.get_historical_data(
                symbol=self.symbol,
                timeframe=self.current_strategy.timeframe,
                start_date=start_date,
                end_date=end_date,
                count=1000,
                source=self.data_source
            )
            
            return data
            
        except Exception as e:
            logger.error(f"Error getting historical data: {e}")
            return pd.DataFrame()
    
    def _prepare_strategy_data(self, current_data: pd.DataFrame) -> pd.DataFrame:
        """Prepare data for strategy analysis."""
        try:
            # Get more historical context
            historical_data = self._get_historical_data_for_strategy()
            
            if historical_data.empty:
                return current_data
            
            # Combine historical and current data
            combined_data = pd.concat([historical_data, current_data]).drop_duplicates()
            combined_data = combined_data.sort_index()
            
            return combined_data
            
        except Exception as e:
            logger.error(f"Error preparing strategy data: {e}")
            return current_data
    
    def _update_current_prices(self, market_data: pd.DataFrame):
        """Update current price data."""
        if not market_data.empty:
            latest_bar = market_data.iloc[-1]
            self.last_price_data = {
                'bid': latest_bar['close'] - (self.spread_pips * 0.0001),  # Approximate bid
                'ask': latest_bar['close'] + (self.spread_pips * 0.0001),  # Approximate ask
                'last': latest_bar['close'],
                'timestamp': latest_bar.name
            }
    
    def _update_positions(self):
        """Update unrealized P&L for open positions."""
        if not self.last_price_data:
            return
        
        current_price = self.last_price_data['last']
        
        for position in self.positions:
            position.current_price = current_price
            
            if position.side == 'long':
                position.unrealized_pnl = (current_price - position.entry_price) * position.volume
            else:  # short
                position.unrealized_pnl = (position.entry_price - current_price) * position.volume
    
    def _check_exit_conditions(self):
        """Check stop loss and take profit conditions."""
        if not self.last_price_data:
            return
        
        current_price = self.last_price_data['last']
        positions_to_close = []
        
        for position in self.positions:
            exit_reason = None
            
            # Check stop loss
            if position.stop_loss:
                if ((position.side == 'long' and current_price <= position.stop_loss) or
                    (position.side == 'short' and current_price >= position.stop_loss)):
                    exit_reason = "Stop Loss"
            
            # Check take profit
            if position.take_profit and not exit_reason:
                if ((position.side == 'long' and current_price >= position.take_profit) or
                    (position.side == 'short' and current_price <= position.take_profit)):
                    exit_reason = "Take Profit"
            
            if exit_reason:
                positions_to_close.append((position, exit_reason))
        
        # Close positions that hit exit conditions
        for position, reason in positions_to_close:
            self._close_position(position, reason)
    
    def _should_process_signal(self, signal: TradingSignal) -> bool:
        """Check if signal should be processed."""
        # Check position limits
        if (signal.signal_type in [SignalType.BUY, SignalType.SELL] and 
            len(self.positions) >= self.max_positions):
            return False
        
        # Check if we have current price data
        if not self.last_price_data:
            return False
        
        return True
    
    def _process_signal(self, signal: TradingSignal):
        """Process a trading signal."""
        try:
            if signal.signal_type == SignalType.BUY:
                self._open_long_position(signal)
            elif signal.signal_type == SignalType.SELL:
                self._open_short_position(signal)
            elif signal.signal_type == SignalType.CLOSE_LONG:
                self._close_long_positions("Signal close")
            elif signal.signal_type == SignalType.CLOSE_SHORT:
                self._close_short_positions("Signal close")
                
        except Exception as e:
            logger.error(f"Error processing signal: {e}")
    
    def _open_long_position(self, signal: TradingSignal):
        """Open a long position."""
        try:
            # Calculate position size
            volume = self._calculate_position_size(signal)
            
            # Apply spread and slippage
            entry_price = self.last_price_data['ask'] + (self.slippage_pips * 0.0001)
            
            # Create position
            self.position_counter += 1
            position = PaperPosition(
                id=f"POS_{self.position_counter}",
                symbol=self.symbol,
                side='long',
                volume=volume,
                entry_price=entry_price,
                entry_time=datetime.now(),
                stop_loss=signal.stop_loss,
                take_profit=signal.take_profit,
                current_price=entry_price,
                strategy=self.current_strategy.name
            )
            
            self.positions.append(position)
            
            # Deduct commission
            commission_cost = volume * entry_price * self.commission
            self.current_balance -= commission_cost
            
            logger.info(f"Opened long position: {volume} lots at {entry_price}")
            
        except Exception as e:
            logger.error(f"Error opening long position: {e}")
    
    def _open_short_position(self, signal: TradingSignal):
        """Open a short position."""
        try:
            # Calculate position size
            volume = self._calculate_position_size(signal)
            
            # Apply spread and slippage
            entry_price = self.last_price_data['bid'] - (self.slippage_pips * 0.0001)
            
            # Create position
            self.position_counter += 1
            position = PaperPosition(
                id=f"POS_{self.position_counter}",
                symbol=self.symbol,
                side='short',
                volume=volume,
                entry_price=entry_price,
                entry_time=datetime.now(),
                stop_loss=signal.stop_loss,
                take_profit=signal.take_profit,
                current_price=entry_price,
                strategy=self.current_strategy.name
            )
            
            self.positions.append(position)
            
            # Deduct commission
            commission_cost = volume * entry_price * self.commission
            self.current_balance -= commission_cost
            
            logger.info(f"Opened short position: {volume} lots at {entry_price}")
            
        except Exception as e:
            logger.error(f"Error opening short position: {e}")
    
    def _close_long_positions(self, reason: str):
        """Close all long positions."""
        long_positions = [pos for pos in self.positions if pos.side == 'long']
        for position in long_positions:
            self._close_position(position, reason)
    
    def _close_short_positions(self, reason: str):
        """Close all short positions."""
        short_positions = [pos for pos in self.positions if pos.side == 'short']
        for position in short_positions:
            self._close_position(position, reason)
    
    def _close_position(self, position: PaperPosition, reason: str = "Manual close"):
        """Close a specific position."""
        try:
            # Determine exit price with spread and slippage
            if position.side == 'long':
                exit_price = self.last_price_data['bid'] - (self.slippage_pips * 0.0001)
            else:  # short
                exit_price = self.last_price_data['ask'] + (self.slippage_pips * 0.0001)
            
            # Calculate P&L
            if position.side == 'long':
                pnl = (exit_price - position.entry_price) * position.volume
            else:  # short
                pnl = (position.entry_price - exit_price) * position.volume
            
            pnl_pct = (pnl / (position.entry_price * position.volume)) * 100
            
            # Calculate commission
            commission_cost = position.volume * exit_price * self.commission
            
            # Net P&L after commission
            net_pnl = pnl - commission_cost
            
            # Update balance
            self.current_balance += net_pnl
            
            # Create trade record
            trade = PaperTrade(
                id=position.id,
                symbol=position.symbol,
                side=position.side,
                volume=position.volume,
                entry_price=position.entry_price,
                exit_price=exit_price,
                entry_time=position.entry_time,
                exit_time=datetime.now(),
                pnl=net_pnl,
                pnl_pct=pnl_pct,
                commission=commission_cost,
                strategy=position.strategy,
                exit_reason=reason
            )
            
            self.completed_trades.append(trade)
            
            # Remove position
            self.positions.remove(position)
            
            # Update drawdown
            self._update_drawdown()
            
            logger.info(f"Closed {position.side} position: P&L = {net_pnl:.2f} ({reason})")
            
        except Exception as e:
            logger.error(f"Error closing position: {e}")
    
    def _close_all_positions(self, reason: str):
        """Close all open positions."""
        positions_to_close = self.positions.copy()
        for position in positions_to_close:
            self._close_position(position, reason)
    
    def _calculate_position_size(self, signal: TradingSignal) -> float:
        """Calculate position size based on risk management."""
        try:
            if self.current_strategy:
                volume = self.current_strategy.calculate_position_size(
                    self.current_balance, 
                    self.risk_per_trade
                )
            else:
                # Default position sizing
                risk_amount = self.current_balance * self.risk_per_trade
                
                if signal.stop_loss:
                    stop_distance = abs(signal.price - signal.stop_loss)
                    pip_value = 1  # Simplified for XAUUSD
                    stop_distance_pips = stop_distance * 10000
                    
                    volume = risk_amount / (stop_distance_pips * pip_value)
                else:
                    volume = 0.01  # Minimum volume
            
            # Ensure reasonable limits
            volume = max(0.01, min(volume, 10.0))
            volume = round(volume, 2)
            
            return volume
            
        except Exception as e:
            logger.error(f"Error calculating position size: {e}")
            return 0.01
    
    def _update_equity_curve(self):
        """Update equity curve."""
        current_equity = self.current_balance + sum(pos.unrealized_pnl for pos in self.positions)
        
        self.equity_curve.append({
            'timestamp': datetime.now(),
            'balance': self.current_balance,
            'equity': current_equity,
            'unrealized_pnl': sum(pos.unrealized_pnl for pos in self.positions),
            'positions_count': len(self.positions)
        })
        
        # Keep only recent data (last 1000 points)
        if len(self.equity_curve) > 1000:
            self.equity_curve = self.equity_curve[-1000:]
    
    def _update_daily_stats(self):
        """Update daily statistics."""
        today = datetime.now().date()
        
        if today not in self.daily_stats:
            self.daily_stats[today] = {
                'trades': 0,
                'pnl': 0.0,
                'winning_trades': 0,
                'losing_trades': 0
            }
        
        # Count today's trades
        today_trades = [t for t in self.completed_trades 
                       if t.exit_time.date() == today]
        
        if today_trades:
            self.daily_stats[today] = {
                'trades': len(today_trades),
                'pnl': sum(t.pnl for t in today_trades),
                'winning_trades': len([t for t in today_trades if t.pnl > 0]),
                'losing_trades': len([t for t in today_trades if t.pnl < 0])
            }
    
    def _update_drawdown(self):
        """Update maximum drawdown."""
        current_equity = self.current_balance + sum(pos.unrealized_pnl for pos in self.positions)
        
        if current_equity > self.max_balance:
            self.max_balance = current_equity
            self.current_drawdown = 0.0
        else:
            self.current_drawdown = (self.max_balance - current_equity) / self.max_balance
            if self.current_drawdown > self.max_drawdown:
                self.max_drawdown = self.current_drawdown
    
    def get_trading_status(self) -> Dict:
        """Get current paper trading status."""
        current_equity = self.current_balance + sum(pos.unrealized_pnl for pos in self.positions)
        total_return = current_equity - self.initial_balance
        total_return_pct = (total_return / self.initial_balance) * 100
        
        return {
            'is_trading': self.is_trading,
            'initial_balance': self.initial_balance,
            'current_balance': self.current_balance,
            'current_equity': current_equity,
            'total_return': total_return,
            'total_return_pct': total_return_pct,
            'max_drawdown': self.max_drawdown * 100,
            'positions_count': len(self.positions),
            'completed_trades': len(self.completed_trades),
            'strategy': self.current_strategy.name if self.current_strategy else None,
            'symbol': self.symbol,
            'last_price': self.last_price_data.get('last', 0),
            'positions': [self._position_to_dict(pos) for pos in self.positions]
        }
    
    def _position_to_dict(self, position: PaperPosition) -> Dict:
        """Convert position to dictionary."""
        return {
            'id': position.id,
            'symbol': position.symbol,
            'side': position.side,
            'volume': position.volume,
            'entry_price': position.entry_price,
            'current_price': position.current_price,
            'unrealized_pnl': position.unrealized_pnl,
            'entry_time': position.entry_time.isoformat(),
            'stop_loss': position.stop_loss,
            'take_profit': position.take_profit,
            'strategy': position.strategy
        }
    
    def get_performance_summary(self) -> Dict:
        """Get performance summary."""
        if not self.completed_trades:
            return {}
        
        trades_df = pd.DataFrame([{
            'pnl': t.pnl,
            'pnl_pct': t.pnl_pct,
            'side': t.side,
            'exit_time': t.exit_time,
            'duration': (t.exit_time - t.entry_time).total_seconds() / 3600
        } for t in self.completed_trades])
        
        winning_trades = trades_df[trades_df['pnl'] > 0]
        losing_trades = trades_df[trades_df['pnl'] < 0]
        
        return {
            'total_trades': len(self.completed_trades),
            'winning_trades': len(winning_trades),
            'losing_trades': len(losing_trades),
            'win_rate': len(winning_trades) / len(self.completed_trades) * 100,
            'avg_win': winning_trades['pnl'].mean() if len(winning_trades) > 0 else 0,
            'avg_loss': losing_trades['pnl'].mean() if len(losing_trades) > 0 else 0,
            'largest_win': trades_df['pnl'].max(),
            'largest_loss': trades_df['pnl'].min(),
            'avg_trade_duration': trades_df['duration'].mean(),
            'profit_factor': abs(winning_trades['pnl'].sum() / losing_trades['pnl'].sum()) if len(losing_trades) > 0 else float('inf')
        }
