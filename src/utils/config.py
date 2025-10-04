"""
Configuration Manager
Handles loading and saving application settings
"""

import json
import os
from pathlib import Path
from typing import Optional, Dict, Any


class Config:
    """Application configuration manager"""
    
    DEFAULT_CONFIG = {
        "hue_bridge_ip": "",
        "hue_light_name": None,  # None means all lights
        "rodecaster_vendor_id": "0x19f7",
        "rodecaster_product_id": "0x0011",
        "update_interval_ms": 50,
        "brightness_threshold": 2,
        "hue_threshold": 500,
        "transition_time": 1,
        "slider_2_enabled": True,
        "slider_3_enabled": True,
        "slider_4_enabled": False,
        "theme": "dark",
        "window_geometry": "900x750",
        "use_midi": True,
        "midi_cc_line_2": 15,
        "midi_cc_line_3": 14,
        "midi_cc_line_4": 13,
        "calibration": {
            "line_2": {"min": 0, "max": 127},
            "line_3": {"min": 0, "max": 127},
            "line_4": {"min": 0, "max": 127}
        }
    }
    
    def __init__(self, config_file: str = "config.json"):
        """
        Initialize configuration manager
        
        Args:
            config_file: Path to config file (relative to project root)
        """
        self.config_file = self._get_config_path(config_file)
        self.settings: Dict[str, Any] = {}
        self.load()
    
    def _get_config_path(self, config_file: str) -> Path:
        """Get the full path to the config file"""
        # Store config in the project root directory
        if os.path.isabs(config_file):
            return Path(config_file)
        
        # Get the project root (parent of src directory)
        current_dir = Path(__file__).parent.parent.parent
        return current_dir / config_file
    
    def load(self) -> None:
        """Load configuration from file"""
        self.settings = self.DEFAULT_CONFIG.copy()
        
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r') as f:
                    loaded_config = json.load(f)
                    self.settings.update(loaded_config)
            except Exception as e:
                print(f"Error loading config: {e}")
                print("Using default configuration")
    
    def save(self) -> bool:
        """
        Save configuration to file
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Create parent directory if it doesn't exist
            self.config_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(self.config_file, 'w') as f:
                json.dump(self.settings, f, indent=2)
            return True
        except Exception as e:
            print(f"Error saving config: {e}")
            return False
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get a configuration value
        
        Args:
            key: Configuration key
            default: Default value if key doesn't exist
            
        Returns:
            Configuration value or default
        """
        return self.settings.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """
        Set a configuration value
        
        Args:
            key: Configuration key
            value: Value to set
        """
        self.settings[key] = value
    
    def update(self, updates: Dict[str, Any]) -> None:
        """
        Update multiple configuration values
        
        Args:
            updates: Dictionary of key-value pairs to update
        """
        self.settings.update(updates)
    
    def reset_to_defaults(self) -> None:
        """Reset all settings to defaults"""
        self.settings = self.DEFAULT_CONFIG.copy()
    
    @property
    def hue_bridge_ip(self) -> str:
        """Get Hue Bridge IP address"""
        return self.get("hue_bridge_ip", "")
    
    @hue_bridge_ip.setter
    def hue_bridge_ip(self, value: str) -> None:
        """Set Hue Bridge IP address"""
        self.set("hue_bridge_ip", value)
    
    @property
    def hue_light_name(self) -> Optional[str]:
        """Get Hue light name (None for all lights)"""
        return self.get("hue_light_name")
    
    @hue_light_name.setter
    def hue_light_name(self, value: Optional[str]) -> None:
        """Set Hue light name"""
        self.set("hue_light_name", value)
    
    @property
    def rodecaster_vendor_id(self) -> int:
        """Get Rodecaster vendor ID"""
        vid_str = self.get("rodecaster_vendor_id", "0x19f7")
        return int(vid_str, 16) if isinstance(vid_str, str) else vid_str
    
    @property
    def rodecaster_product_id(self) -> int:
        """Get Rodecaster product ID"""
        pid_str = self.get("rodecaster_product_id", "0x0014")
        return int(pid_str, 16) if isinstance(pid_str, str) else pid_str
