"""
Live Chart Visualization for Trading Bot
Shows real-time price data with trade entry/exit markers
"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import asyncio
import logging

class LiveChart:
    """Manages live chart visualization with trade markers"""
    
    def __init__(self, symbol: str = 'XAUUSD', timeframe: str = '5m'):
        """
        Initialize live chart
        
        Args:
            symbol: Trading symbol
            timeframe: Chart timeframe
        """
        self.symbol = symbol
        self.timeframe = timeframe
        self.logger = logging.getLogger(__name__)
        self.trade_markers = []
        self.price_data = pd.DataFrame()
        
    def create_candlestick_chart(self, data: pd.DataFrame, 
                               trade_entries: List[Dict] = None,
                               trade_exits: List[Dict] = None) -> go.Figure:
        """
        Create candlestick chart with trade markers
        
        Args:
            data: OHLCV DataFrame with timestamp index
            trade_entries: List of trade entry points
            trade_exits: List of trade exit points
            
        Returns:
            Plotly figure object
        """
        if data.empty:
            # Return empty chart
            fig = go.Figure()
            fig.add_annotation(
                text="No data available",
                xref="paper", yref="paper",
                x=0.5, y=0.5, showarrow=False,
                font=dict(size=20, color="gray")
            )
            return fig
        
        # Create subplots
        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.03,
            subplot_titles=(f'{self.symbol} - {self.timeframe}', 'Volume'),
            row_width=[0.7, 0.3]
        )
        
        # Add candlestick chart
        fig.add_trace(
            go.Candlestick(
                x=data.index,
                open=data['open'],
                high=data['high'],
                low=data['low'],
                close=data['close'],
                name='Price',
                increasing_line_color='#00ff88',
                decreasing_line_color='#ff4444'
            ),
            row=1, col=1
        )
        
        # Add volume bars
        colors = ['#00ff88' if close >= open else '#ff4444' 
                 for close, open in zip(data['close'], data['open'])]
        
        fig.add_trace(
            go.Bar(
                x=data.index,
                y=data['volume'],
                name='Volume',
                marker_color=colors,
                opacity=0.7
            ),
            row=2, col=1
        )
        
        # Add trade entry markers
        if trade_entries:
            for entry in trade_entries:
                color = '#00ff00' if entry['type'].lower() == 'buy' else '#ff0000'
                symbol_marker = 'triangle-up' if entry['type'].lower() == 'buy' else 'triangle-down'
                
                fig.add_trace(
                    go.Scatter(
                        x=[entry['timestamp']],
                        y=[entry['price']],
                        mode='markers',
                        marker=dict(
                            symbol=symbol_marker,
                            size=15,
                            color=color,
                            line=dict(width=2, color='white')
                        ),
                        name=f"Entry {entry['type'].upper()}",
                        text=f"Entry: {entry['type'].upper()}<br>Price: {entry['price']}<br>Volume: {entry.get('volume', 'N/A')}",
                        hovertemplate='%{text}<extra></extra>',
                        showlegend=True
                    ),
                    row=1, col=1
                )
        
        # Add trade exit markers
        if trade_exits:
            for exit_trade in trade_exits:
                fig.add_trace(
                    go.Scatter(
                        x=[exit_trade['timestamp']],
                        y=[exit_trade['price']],
                        mode='markers',
                        marker=dict(
                            symbol='x',
                            size=12,
                            color='#ffff00',
                            line=dict(width=2, color='black')
                        ),
                        name="Exit",
                        text=f"Exit<br>Price: {exit_trade['price']}<br>P&L: {exit_trade.get('profit', 'N/A')}",
                        hovertemplate='%{text}<extra></extra>',
                        showlegend=True
                    ),
                    row=1, col=1
                )
        
        # Update layout
        fig.update_layout(
            title=f'{self.symbol} Live Chart - {self.timeframe}',
            xaxis_title='Time',
            yaxis_title='Price',
            template='plotly_dark',
            height=600,
            showlegend=True,
            legend=dict(
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            )
        )
        
        # Remove rangeslider for cleaner look
        fig.update_layout(xaxis_rangeslider_visible=False)
        
        # Update y-axis for volume
        fig.update_yaxes(title_text="Volume", row=2, col=1)
        
        return fig
    
    def add_technical_indicators(self, fig: go.Figure, data: pd.DataFrame, 
                               indicators: Dict[str, Any] = None) -> go.Figure:
        """
        Add technical indicators to the chart
        
        Args:
            fig: Plotly figure
            data: Price data
            indicators: Dictionary of indicators to add
            
        Returns:
            Updated figure
        """
        if indicators is None or data.empty:
            return fig
        
        # Add moving averages
        if 'ema_20' in indicators and 'ema_20' in data.columns:
            fig.add_trace(
                go.Scatter(
                    x=data.index,
                    y=data['ema_20'],
                    mode='lines',
                    name='EMA 20',
                    line=dict(color='#ffa500', width=1)
                ),
                row=1, col=1
            )
        
        if 'ema_50' in indicators and 'ema_50' in data.columns:
            fig.add_trace(
                go.Scatter(
                    x=data.index,
                    y=data['ema_50'],
                    mode='lines',
                    name='EMA 50',
                    line=dict(color='#00bfff', width=1)
                ),
                row=1, col=1
            )
        
        # Add Bollinger Bands
        if 'bb_upper' in indicators and all(col in data.columns for col in ['bb_upper', 'bb_lower', 'bb_middle']):
            fig.add_trace(
                go.Scatter(
                    x=data.index,
                    y=data['bb_upper'],
                    mode='lines',
                    name='BB Upper',
                    line=dict(color='#888888', width=1, dash='dash'),
                    showlegend=False
                ),
                row=1, col=1
            )
            
            fig.add_trace(
                go.Scatter(
                    x=data.index,
                    y=data['bb_lower'],
                    mode='lines',
                    name='BB Lower',
                    line=dict(color='#888888', width=1, dash='dash'),
                    fill='tonexty',
                    fillcolor='rgba(136,136,136,0.1)',
                    showlegend=False
                ),
                row=1, col=1
            )
            
            fig.add_trace(
                go.Scatter(
                    x=data.index,
                    y=data['bb_middle'],
                    mode='lines',
                    name='BB Middle',
                    line=dict(color='#888888', width=1)
                ),
                row=1, col=1
            )
        
        return fig
    
    def create_performance_chart(self, trades: List[Dict], account_balance: List[Dict]) -> go.Figure:
        """
        Create performance chart showing P&L over time
        
        Args:
            trades: List of completed trades
            account_balance: List of account balance snapshots
            
        Returns:
            Plotly figure
        """
        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.1,
            subplot_titles=('Account Balance', 'Trade P&L'),
            row_heights=[0.6, 0.4]
        )
        
        # Account balance over time
        if account_balance:
            balance_df = pd.DataFrame(account_balance)
            fig.add_trace(
                go.Scatter(
                    x=balance_df['timestamp'],
                    y=balance_df['balance'],
                    mode='lines',
                    name='Balance',
                    line=dict(color='#00ff88', width=2)
                ),
                row=1, col=1
            )
            
            fig.add_trace(
                go.Scatter(
                    x=balance_df['timestamp'],
                    y=balance_df['equity'],
                    mode='lines',
                    name='Equity',
                    line=dict(color='#0088ff', width=2)
                ),
                row=1, col=1
            )
        
        # Individual trade P&L
        if trades:
            trades_df = pd.DataFrame(trades)
            colors = ['#00ff88' if profit > 0 else '#ff4444' for profit in trades_df['profit']]
            
            fig.add_trace(
                go.Bar(
                    x=trades_df['close_time'],
                    y=trades_df['profit'],
                    name='Trade P&L',
                    marker_color=colors
                ),
                row=2, col=1
            )
        
        fig.update_layout(
            title='Trading Performance',
            template='plotly_dark',
            height=500,
            showlegend=True
        )
        
        return fig
    
    def update_chart_data(self, new_data: pd.DataFrame):
        """Update chart with new price data"""
        self.price_data = new_data
        
    def add_trade_marker(self, trade_type: str, price: float, timestamp: datetime, 
                        volume: float = None, comment: str = ""):
        """Add a trade marker to the chart"""
        marker = {
            'type': trade_type,
            'price': price,
            'timestamp': timestamp,
            'volume': volume,
            'comment': comment
        }
        self.trade_markers.append(marker)
        
    def clear_trade_markers(self):
        """Clear all trade markers"""
        self.trade_markers = []
