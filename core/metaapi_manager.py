"""
MetaAPI Manager for MetaTrader 5 connectivity
Handles connection, trading operations through MetaAPI
Account type (live/demo) is managed by MetaAPI - app focuses on trading functions only
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import os
from dataclasses import dataclass

try:
    import pandas as pd
except ImportError:
    print("Warning: pandas not installed. Some features may not work.")
    pd = None

try:
    from metaapi_cloud_sdk import MetaApi
except ImportError:
    print("Error: metaapi-cloud-sdk not installed. Please run: pip install metaapi-cloud-sdk")
    raise

@dataclass
class TradePosition:
    """Represents a trading position"""
    id: str
    symbol: str
    type: str  # 'buy' or 'sell'
    volume: float
    open_price: float
    current_price: float
    profit: float
    open_time: datetime
    comment: str = ""

@dataclass
class TradeOrder:
    """Represents a trade order"""
    symbol: str
    type: str  # 'buy' or 'sell'
    volume: float
    price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    comment: str = ""

class MetaAPIManager:
    """Manages MetaAPI connections and trading operations"""
    
    def __init__(self, token: str, account_id: str):
        """
        Initialize MetaAPI Manager
        
        Args:
            token: MetaAPI token
            account_id: MetaTrader account ID (live or demo - handled by MetaAPI)
        """
        self.token = token
        self.account_id = account_id
        self.api = MetaApi(token)
        self.account = None
        self.connection = None
        self.is_connected = False
        self.logger = logging.getLogger(__name__)
        
    async def connect(self) -> bool:
        """Connect to MetaAPI and establish trading connection"""
        try:
            self.logger.info(f"Connecting to MetaAPI account: {self.account_id}")
            
            # Get account (MetaAPI handles live/demo distinction)
            self.account = await self.api.metatrader_account_api.get_account(self.account_id)
            
            # Deploy and connect
            await self.account.deploy()
            await self.account.wait_connected()
            
            # Establish RPC connection
            self.connection = self.account.get_rpc_connection()
            await self.connection.connect()
            await self.connection.wait_synchronized()
            
            self.is_connected = True
            self.logger.info("MetaAPI connection established successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect to MetaAPI: {str(e)}")
            self.is_connected = False
            return False
    
    async def disconnect(self):
        """Disconnect from MetaAPI"""
        try:
            if self.connection:
                await self.connection.close()
            if self.account:
                await self.account.undeploy()
            self.is_connected = False
            self.logger.info("Disconnected from MetaAPI")
        except Exception as e:
            self.logger.error(f"Error disconnecting: {str(e)}")
    
    async def get_account_info(self) -> Dict[str, Any]:
        """Get account information"""
        if not self.is_connected:
            raise Exception("Not connected to MetaAPI")
        
        try:
            account_info = await self.connection.get_account_information()
            return {
                'balance': account_info.get('balance', 0),
                'equity': account_info.get('equity', 0),
                'margin': account_info.get('margin', 0),
                'free_margin': account_info.get('freeMargin', 0),
                'margin_level': account_info.get('marginLevel', 0),
                'currency': account_info.get('currency', 'USD'),
                'leverage': account_info.get('leverage', 1),
                'server': account_info.get('server', ''),
                'name': account_info.get('name', ''),
                'account_type': 'Live' if account_info.get('tradeAllowed', False) else 'Demo'
            }
        except Exception as e:
            self.logger.error(f"Failed to get account info: {str(e)}")
            return {}
    
    async def get_positions(self) -> List[TradePosition]:
        """Get all open positions"""
        if not self.is_connected:
            raise Exception("Not connected to MetaAPI")
        
        try:
            positions = await self.connection.get_positions()
            trade_positions = []
            
            for pos in positions:
                trade_pos = TradePosition(
                    id=pos.get('id', ''),
                    symbol=pos.get('symbol', ''),
                    type='buy' if pos.get('type') == 'POSITION_TYPE_BUY' else 'sell',
                    volume=pos.get('volume', 0),
                    open_price=pos.get('openPrice', 0),
                    current_price=pos.get('currentPrice', 0),
                    profit=pos.get('profit', 0),
                    open_time=datetime.fromisoformat(pos.get('time', '').replace('Z', '+00:00')),
                    comment=pos.get('comment', '')
                )
                trade_positions.append(trade_pos)
            
            return trade_positions
            
        except Exception as e:
            self.logger.error(f"Failed to get positions: {str(e)}")
            return []
    
    async def get_symbol_price(self, symbol: str) -> Dict[str, float]:
        """Get current price for a symbol"""
        if not self.is_connected:
            raise Exception("Not connected to MetaAPI")
        
        try:
            price = await self.connection.get_symbol_price(symbol)
            return {
                'bid': price.get('bid', 0),
                'ask': price.get('ask', 0),
                'time': datetime.fromisoformat(price.get('time', '').replace('Z', '+00:00'))
            }
        except Exception as e:
            self.logger.error(f"Failed to get price for {symbol}: {str(e)}")
            return {'bid': 0, 'ask': 0, 'time': datetime.now()}
    
    async def place_market_order(self, order: TradeOrder) -> Dict[str, Any]:
        """Place a market order"""
        if not self.is_connected:
            raise Exception("Not connected to MetaAPI")
        
        try:
            request = {
                'actionType': 'ORDER_TYPE_BUY' if order.type.lower() == 'buy' else 'ORDER_TYPE_SELL',
                'symbol': order.symbol,
                'volume': order.volume,
                'comment': order.comment
            }
            
            if order.stop_loss:
                request['stopLoss'] = order.stop_loss
            if order.take_profit:
                request['takeProfit'] = order.take_profit
            
            result = await self.connection.create_market_order(request)
            
            self.logger.info(f"Market order placed: {order.type} {order.volume} {order.symbol}")
            return {
                'success': True,
                'order_id': result.get('orderId', ''),
                'position_id': result.get('positionId', ''),
                'message': 'Order placed successfully'
            }
            
        except Exception as e:
            self.logger.error(f"Failed to place market order: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'message': 'Failed to place order'
            }
    
    async def close_position(self, position_id: str) -> Dict[str, Any]:
        """Close a position by ID"""
        if not self.is_connected:
            raise Exception("Not connected to MetaAPI")
        
        try:
            result = await self.connection.close_position(position_id)
            self.logger.info(f"Position closed: {position_id}")
            return {
                'success': True,
                'message': 'Position closed successfully'
            }
            
        except Exception as e:
            self.logger.error(f"Failed to close position {position_id}: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'message': 'Failed to close position'
            }
    
    async def get_historical_data(self, symbol: str, timeframe: str, start_time: datetime, 
                                end_time: datetime = None) -> pd.DataFrame:
        """Get historical price data"""
        if not self.is_connected:
            raise Exception("Not connected to MetaAPI")
        
        if end_time is None:
            end_time = datetime.now()
        
        try:
            timeframe_map = {
                '1m': 'PERIOD_M1',
                '5m': 'PERIOD_M5',
                '15m': 'PERIOD_M15',
                '30m': 'PERIOD_M30',
                '1h': 'PERIOD_H1',
                '4h': 'PERIOD_H4',
                '1d': 'PERIOD_D1'
            }
            
            mt_timeframe = timeframe_map.get(timeframe, 'PERIOD_H1')
            
            candles = await self.connection.get_candles(
                symbol=symbol,
                timeframe=mt_timeframe,
                startTime=start_time,
                limit=1000
            )
            
            data = []
            for candle in candles:
                data.append({
                    'timestamp': datetime.fromisoformat(candle.get('time', '').replace('Z', '+00:00')),
                    'open': candle.get('open', 0),
                    'high': candle.get('high', 0),
                    'low': candle.get('low', 0),
                    'close': candle.get('close', 0),
                    'volume': candle.get('tickVolume', 0)
                })
            
            if pd is None:
                self.logger.error("pandas not available - cannot return DataFrame")
                return None
                
            df = pd.DataFrame(data)
            if not df.empty:
                df.set_index('timestamp', inplace=True)
                df.sort_index(inplace=True)
            
            return df
            
        except Exception as e:
            self.logger.error(f"Failed to get historical data: {str(e)}")
            return pd.DataFrame() if pd is not None else None
    
    def is_market_open(self, symbol: str = 'XAUUSD') -> bool:
        """Check if market is open (simplified check)"""
        # Basic market hours check - can be enhanced
        now = datetime.now()
        weekday = now.weekday()
        
        # Market closed on weekends
        if weekday >= 5:  # Saturday = 5, Sunday = 6
            return False
        
        # Market generally open Monday-Friday
        return True
