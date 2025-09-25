import yaml
import os
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)

class Config:
    """Configuration manager for the trading bot."""
    
    def __init__(self, config_file: str = None):
        if config_file is None:
            config_file = os.path.join(os.path.dirname(__file__), 'settings.yaml')
        
        self.config_file = config_file
        self._config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from YAML file."""
        try:
            with open(self.config_file, 'r') as file:
                config = yaml.safe_load(file)
            logger.info(f"Configuration loaded from {self.config_file}")
            return config
        except FileNotFoundError:
            logger.error(f"Configuration file not found: {self.config_file}")
            return {}
        except yaml.YAMLError as e:
            logger.error(f"Error parsing configuration file: {e}")
            return {}
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value by key (supports dot notation)."""
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def set(self, key: str, value: Any):
        """Set configuration value by key (supports dot notation)."""
        keys = key.split('.')
        config = self._config
        
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        config[keys[-1]] = value
    
    def save(self):
        """Save current configuration to file."""
        try:
            with open(self.config_file, 'w') as file:
                yaml.dump(self._config, file, default_flow_style=False)
            logger.info(f"Configuration saved to {self.config_file}")
        except Exception as e:
            logger.error(f"Error saving configuration: {e}")
    
    def reload(self):
        """Reload configuration from file."""
        self._config = self._load_config()
    
    @property
    def trading(self) -> Dict[str, Any]:
        """Get trading configuration."""
        return self.get('trading', {})
    
    @property
    def backtest(self) -> Dict[str, Any]:
        """Get backtest configuration."""
        return self.get('backtest', {})
    
    @property
    def paper_trading(self) -> Dict[str, Any]:
        """Get paper trading configuration."""
        return self.get('paper_trading', {})
    
    @property
    def live_trading(self) -> Dict[str, Any]:
        """Get live trading configuration."""
        return self.get('live_trading', {})
    
    @property
    def strategies(self) -> Dict[str, Any]:
        """Get strategies configuration."""
        return self.get('strategies', {})
    
    @property
    def prop_firms(self) -> Dict[str, Any]:
        """Get prop firms configuration."""
        return self.get('prop_firms', {})
    
    @property
    def logging_config(self) -> Dict[str, Any]:
        """Get logging configuration."""
        return self.get('logging', {})
    
    @property
    def dashboard(self) -> Dict[str, Any]:
        """Get dashboard configuration."""
        return self.get('dashboard', {})
    
    @property
    def alerts(self) -> Dict[str, Any]:
        """Get alerts configuration."""
        return self.get('alerts', {})
    
    @property
    def risk_management(self) -> Dict[str, Any]:
        """Get risk management configuration."""
        return self.get('risk_management', {})

# Global configuration instance
config = Config()
