"""
Rodecaster Pro Device Handler
Manages HID communication with Rodecaster Pro
"""

import pywinusb.hid as hid
from typing import Optional, Callable, List, Tuple
from enum import Enum


class ConnectionStatus(Enum):
    """Device connection status"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"


class RodecasterDevice:
    """Handles communication with Rodecaster Pro via HID"""
    
    def __init__(self, vendor_id: int = 0x19f7, product_id: int = 0x0011):
        """
        Initialize Rodecaster device handler
        
        Args:
            vendor_id: USB Vendor ID
            product_id: USB Product ID
        """
        self.vendor_id = vendor_id
        self.product_id = product_id
        self.device: Optional[hid.HidDevice] = None
        self.status = ConnectionStatus.DISCONNECTED
        
        # Slider values (0-255 typical range)
        self.slider_2 = 0
        self.slider_3 = 0
        self.slider_4 = 0
        
        # Callbacks
        self._data_callback: Optional[Callable[[int, int, int], None]] = None
        self._status_callback: Optional[Callable[[ConnectionStatus, str], None]] = None
        
        # Debug counters
        self._data_count = 0
        self._debug_mode = False
    
    def set_data_callback(self, callback: Callable[[int, int, int], None]) -> None:
        """
        Set callback for when slider data changes
        
        Args:
            callback: Function(slider_2, slider_3, slider_4) to call
        """
        self._data_callback = callback
    
    def set_status_callback(self, callback: Callable[[ConnectionStatus, str], None]) -> None:
        """
        Set callback for status changes
        
        Args:
            callback: Function(status, message) to call
        """
        self._status_callback = callback
    
    def _update_status(self, status: ConnectionStatus, message: str = "") -> None:
        """Update connection status and notify callback"""
        self.status = status
        if self._status_callback:
            self._status_callback(status, message)
    
    def enable_debug_mode(self, enabled: bool = True) -> None:
        """Enable/disable debug output"""
        self._debug_mode = enabled
    
    def find_and_connect(self) -> bool:
        """
        Find and connect to Rodecaster Pro
        
        Returns:
            True if connected successfully
        """
        try:
            self._update_status(ConnectionStatus.CONNECTING, "Searching for Rodecaster Pro...")
            
            all_devices = hid.find_all_hid_devices()
            
            for device in all_devices:
                if (device.vendor_id == self.vendor_id and 
                    device.product_id == self.product_id):
                    
                    self.device = device
                    self.device.open()
                    self.device.set_raw_data_handler(self._handle_data)
                    
                    self._update_status(
                        ConnectionStatus.CONNECTED,
                        f"Connected to {device.product_name}"
                    )
                    return True
            
            # Not found
            self._update_status(
                ConnectionStatus.ERROR,
                "Rodecaster Pro not found. Please check USB connection."
            )
            return False
            
        except Exception as e:
            self._update_status(ConnectionStatus.ERROR, f"Connection error: {str(e)}")
            return False
    
    def disconnect(self) -> None:
        """Disconnect from device"""
        if self.device:
            try:
                self.device.close()
            except:
                pass
            self.device = None
        self._update_status(ConnectionStatus.DISCONNECTED, "Disconnected")
    
    def _handle_data(self, data: List[int]) -> None:
        """
        Handle incoming HID data from Rodecaster
        
        Args:
            data: Raw HID report data
        """
        # Debug output for first few packets
        if self._debug_mode and self._data_count < 10:
            print(f"Raw HID [{self._data_count}]: {[hex(b) for b in data]}")
            self._data_count += 1
        
        # Parse slider data
        # NOTE: These byte positions are estimates and may need adjustment
        # Use the discover_rodecaster.py script to find the correct positions
        
        if len(data) > 10:
            try:
                # Try different parsing strategies
                # Strategy 1: Simple sequential bytes
                new_slider_2 = data[2] if len(data) > 2 else 0
                new_slider_3 = data[3] if len(data) > 3 else 0
                new_slider_4 = data[4] if len(data) > 4 else 0
                
                # Only update and notify if values changed
                if (new_slider_2 != self.slider_2 or 
                    new_slider_3 != self.slider_3 or 
                    new_slider_4 != self.slider_4):
                    
                    self.slider_2 = new_slider_2
                    self.slider_3 = new_slider_3
                    self.slider_4 = new_slider_4
                    
                    if self._data_callback:
                        self._data_callback(self.slider_2, self.slider_3, self.slider_4)
                
            except (IndexError, ValueError):
                pass
    
    def get_slider_values(self) -> Tuple[int, int, int]:
        """
        Get current slider values
        
        Returns:
            Tuple of (slider_2, slider_3, slider_4)
        """
        return (self.slider_2, self.slider_3, self.slider_4)
    
    def is_connected(self) -> bool:
        """Check if device is connected"""
        return self.status == ConnectionStatus.CONNECTED
    
    @staticmethod
    def list_all_devices() -> List[Tuple[str, int, int]]:
        """
        List all HID devices
        
        Returns:
            List of (product_name, vendor_id, product_id) tuples
        """
        devices = []
        try:
            all_devices = hid.find_all_hid_devices()
            for device in all_devices:
                devices.append((
                    device.product_name,
                    device.vendor_id,
                    device.product_id
                ))
        except Exception as e:
            print(f"Error listing devices: {e}")
        return devices
