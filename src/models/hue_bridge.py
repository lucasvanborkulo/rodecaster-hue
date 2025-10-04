"""
Philips Hue Bridge Handler
Manages communication with Philips Hue Bridge

Note: This implementation uses the standard Hue API (HTTP REST) which supports
entertainment areas for targeting specific groups of lights. For true high-speed
entertainment streaming (>20 Hz), the Hue Entertainment API would be needed, which
requires DTLS/UDP protocol and libraries like 'aiohue' or custom implementation.
The current REST API approach provides good performance for manual control use cases.
"""

from phue import Bridge, PhueRegistrationException
from typing import Optional, Callable, List, Dict
from enum import Enum
import random
import time
from .audio_reactive_engine import AudioReactiveEngine


class HueConnectionStatus(Enum):
    """Hue Bridge connection status"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    NEEDS_BUTTON_PRESS = "needs_button_press"
    ERROR = "error"


class HueBridge:
    """Handles communication with Philips Hue Bridge"""
    
    def __init__(self, bridge_ip: str = "", username: str = ""):
        """
        Initialize Hue Bridge handler
        
        Args:
            bridge_ip: IP address of Hue Bridge
            username: Optional pre-configured username
        """
        self.bridge_ip = bridge_ip
        self.username = username
        self.bridge: Optional[Bridge] = None
        self.status = HueConnectionStatus.DISCONNECTED
        self.lights: Dict[str, any] = {}
        
        # Entertainment area support
        self.entertainment_area_id: Optional[str] = None
        self.entertainment_area_lights: List[str] = []  # Light IDs in the entertainment area
        
        # Callbacks
        self._status_callback: Optional[Callable[[HueConnectionStatus, str], None]] = None
        
        # Last values for change detection
        self._last_brightness: Optional[int] = None
        self._last_hue: Optional[int] = None
        
        # Party mode state
        self._party_mode_active = False
        self._party_mode_last_update = 0.0
        self._party_mode_colors = []  # Store current colors for each light
        self._last_color_per_light = {}  # Track last color per light to avoid repeats
        self._current_light_colors = {}  # Current color assignment for each light
        
        # Audio reactive engine for professional color/brightness generation
        self._audio_engine = AudioReactiveEngine()
    
    def set_status_callback(self, callback: Callable[[HueConnectionStatus, str], None]) -> None:
        """
        Set callback for status changes
        
        Args:
            callback: Function(status, message) to call
        """
        self._status_callback = callback
    
    def _update_status(self, status: HueConnectionStatus, message: str = "") -> None:
        """Update connection status and notify callback"""
        self.status = status
        if self._status_callback:
            self._status_callback(status, message)
    
    def set_bridge_ip(self, ip: str) -> None:
        """Set bridge IP address"""
        self.bridge_ip = ip
    
    def set_username(self, username: str) -> None:
        """Set bridge username"""
        self.username = username
    
    def connect(self, bridge_ip: Optional[str] = None, username: Optional[str] = None) -> bool:
        """
        Connect to Hue Bridge
        
        Args:
            bridge_ip: Optional IP address (uses stored IP if not provided)
            username: Optional username (uses stored username if not provided)
            
        Returns:
            True if connected successfully
        """
        if bridge_ip:
            self.bridge_ip = bridge_ip
        
        if username:
            self.username = username
        
        if not self.bridge_ip:
            self._update_status(HueConnectionStatus.ERROR, "No bridge IP address configured")
            return False
        
        try:
            self._update_status(HueConnectionStatus.CONNECTING, f"Connecting to {self.bridge_ip}...")
            
            # Create bridge with username if available
            if self.username:
                self.bridge = Bridge(self.bridge_ip, username=self.username)
            else:
                self.bridge = Bridge(self.bridge_ip)
            
            self.bridge.connect()
            
            # Get available lights
            self.lights = self.bridge.get_light_objects('name')
            
            light_count = len(self.lights)
            self._update_status(
                HueConnectionStatus.CONNECTED,
                f"Connected! Found {light_count} light(s)"
            )
            return True
            
        except PhueRegistrationException:
            self._update_status(
                HueConnectionStatus.NEEDS_BUTTON_PRESS,
                "Press the button on your Hue Bridge, then click 'Connect' again"
            )
            return False
            
        except Exception as e:
            self._update_status(HueConnectionStatus.ERROR, f"Connection error: {str(e)}")
            return False
    
    def disconnect(self) -> None:
        """Disconnect from bridge"""
        self.bridge = None
        self.lights = {}
        self._update_status(HueConnectionStatus.DISCONNECTED, "Disconnected")
    
    def is_connected(self) -> bool:
        """Check if connected to bridge"""
        return self.status == HueConnectionStatus.CONNECTED and self.bridge is not None
    
    def get_light_names(self) -> List[str]:
        """
        Get list of available light names
        
        Returns:
            List of light names
        """
        return list(self.lights.keys()) if self.lights else []
    
    def set_entertainment_area(self, area_id: str) -> bool:
        """
        Set the entertainment area to control
        
        Args:
            area_id: Entertainment area group ID
            
        Returns:
            True if area was found and configured
        """
        if not self.is_connected():
            print("[HueBridge] Cannot set entertainment area - not connected")
            return False
        
        try:
            import requests
            url = f"http://{self.bridge_ip}/api/{self.username}/groups/{area_id}"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                group_data = response.json()
                if group_data.get('type') == 'Entertainment':
                    self.entertainment_area_id = area_id
                    self.entertainment_area_lights = group_data.get('lights', [])
                    area_name = group_data.get('name', 'Unknown')
                    print(f"[HueBridge] Entertainment area set: {area_name} ({len(self.entertainment_area_lights)} lights)")
                    return True
                else:
                    print(f"[HueBridge] Group {area_id} is not an entertainment area")
                    return False
            else:
                print(f"[HueBridge] Failed to get entertainment area {area_id}: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"[HueBridge] Error setting entertainment area: {e}")
            return False
    
    def get_entertainment_area_info(self) -> Dict[str, any]:
        """
        Get entertainment area info
        
        Returns:
            Dict with 'area_id' and 'light_count' keys
        """
        return {
            'area_id': self.entertainment_area_id,
            'light_count': len(self.entertainment_area_lights)
        }
    
    def map_brightness(self, slider_value: int, slider_max: int = 255) -> int:
        """
        Map slider value to Hue brightness (1-254)
        
        Args:
            slider_value: Raw slider value
            slider_max: Maximum slider value
            
        Returns:
            Brightness value (1-254)
        """
        brightness = int((slider_value / slider_max) * 254)
        return max(1, min(254, brightness))
    
    def map_hue(self, slider_value: int, slider_max: int = 255) -> int:
        """
        Map slider value to Hue color (0-65535)
        
        Args:
            slider_value: Raw slider value
            slider_max: Maximum slider value
            
        Returns:
            Hue value (0-65535)
        """
        hue = int((slider_value / slider_max) * 65535)
        return max(0, min(65535, hue))
    
    def update_lights(
        self,
        brightness_slider: Optional[int] = None,
        hue_slider: Optional[int] = None,
        light_name: Optional[str] = None,
        brightness_threshold: int = 2,
        hue_threshold: int = 500,
        transition_time: int = 1
    ) -> bool:
        """
        Update light(s) based on slider values
        
        Args:
            brightness_slider: Brightness slider value (0-255)
            hue_slider: Hue slider value (0-255)
            light_name: Specific light name (None for all lights)
            brightness_threshold: Minimum change to trigger update
            hue_threshold: Minimum hue change to trigger update
            transition_time: Transition time in 100ms units
            
        Returns:
            True if update was sent
        """
        if not self.is_connected():
            return False
        
        try:
            command = {'on': True, 'transitiontime': transition_time}
            needs_update = False
            
            # Check brightness
            if brightness_slider is not None:
                brightness = self.map_brightness(brightness_slider)
                if (self._last_brightness is None or 
                    abs(brightness - self._last_brightness) > brightness_threshold):
                    command['bri'] = brightness
                    self._last_brightness = brightness
                    needs_update = True
            
            # Check hue
            if hue_slider is not None:
                hue = self.map_hue(hue_slider)
                if (self._last_hue is None or 
                    abs(hue - self._last_hue) > hue_threshold):
                    command['hue'] = hue
                    command['sat'] = 254  # Full saturation
                    self._last_hue = hue
                    needs_update = True
            
            # Send update if needed
            if needs_update:
                if light_name and light_name in self.lights:
                    # Update specific light by name
                    self.bridge.set_light(light_name, command)
                elif self.entertainment_area_id and self.entertainment_area_lights:
                    # Update lights in entertainment area (by light ID)
                    for light_id in self.entertainment_area_lights:
                        self.bridge.set_light(int(light_id), command)
                else:
                    # Update all lights (by name)
                    for light_name_key in self.lights.keys():
                        self.bridge.set_light(light_name_key, command)
                return True
            
            return False
            
        except Exception as e:
            print(f"Error updating lights: {e}")
            return False
    
    def get_current_state(self) -> Dict[str, any]:
        """
        Get current brightness and hue values
        
        Returns:
            Dict with 'brightness' and 'hue' keys
        """
        return {
            'brightness': self._last_brightness,
            'hue': self._last_hue
        }
    
    def party_mode_update(
        self,
        intensity: float,
        audio_data: Optional[Dict[str, float]] = None,
        light_name: Optional[str] = None,
        brightness_value: float = 0.5
    ) -> bool:
        """
        Update lights with party mode effects based on audio
        
        Args:
            intensity: Party mode intensity/range (0.0 - 1.0) - controls brightness variation range
            audio_data: Dict with 'amplitude', 'bass', 'mid', 'treble', 'beat_detected' keys
            light_name: Specific light name (None for all lights)
            brightness_value: Median brightness (0.0 - 1.0) - center point of brightness range
            
        Returns:
            True if update was sent
        """
        start_time = time.time()
        print(f"[HueBridge] ⏱️  START party_mode_update at {start_time:.6f}")
        
        if not self.is_connected():
            print(f"[HueBridge] ❌ Not connected")
            return False
        
        # If intensity is 0, disable party mode
        if intensity <= 0.01:
            if self._party_mode_active:
                self._party_mode_active = False
                print("[HueBridge] Party mode disabled")
            return False
        
        # Enable party mode if not already active
        if not self._party_mode_active:
            self._party_mode_active = True
            print("[HueBridge] Party mode enabled")
        
        # Rate limiting for MAXIMUM speed with Hue API
        # Entertainment mode: Use fastest possible updates
        # Standard API: ~10Hz, Entertainment API: ~60Hz (we're using standard for now)
        current_time = time.time()
        
        # Use entertainment area if available for faster updates
        if self.entertainment_area_id:
            # Entertainment mode: Can go up to 60Hz
            min_update_interval = 0.016  # ~60 FPS constant
        else:
            # Standard API: Maximum ~20Hz to avoid overload
            min_update_interval = 0.05 - (intensity * 0.03)  # 0.02s to 0.05s (50Hz to 20Hz)
        
        # Check rate limit
        time_since_last = current_time - self._party_mode_last_update
        if time_since_last < min_update_interval:
            # Rate limited - skip this update
            print(f"[HueBridge] ⏸️  BLOCKED: Too fast ({time_since_last*1000:.1f}ms < {min_update_interval*1000:.1f}ms required)")
            return False
        
        print(f"[HueBridge] ✅ Rate limit passed ({time_since_last*1000:.1f}ms >= {min_update_interval*1000:.1f}ms)")
        self._party_mode_last_update = current_time
        
        try:
            # Get lights to control
            target_lights = []
            
            if light_name and light_name in self.lights:
                target_lights = [light_name]
            elif self.entertainment_area_id and self.entertainment_area_lights:
                # Get light names from IDs
                for light_id in self.entertainment_area_lights:
                    for name, light_obj in self.lights.items():
                        if str(light_obj.light_id) == str(light_id):
                            target_lights.append(name)
                            break
            else:
                target_lights = list(self.lights.keys())
            
            if not target_lights:
                return False
            
            light_count = len(target_lights)
            
            # Calculate actual update rate for logging
            update_rate = 1.0 / min_update_interval if min_update_interval > 0 else 0
            print(f"[HueBridge] 🎵 Party mode: {light_count} lights @ {update_rate:.1f}Hz, range={intensity:.2f}, median_bri={brightness_value:.2f}")
            
            # Generate effects based on audio data
            gen_start = time.time()
            print(f"[HueBridge] 🔧 Generating commands...")
            
            if audio_data:
                self._apply_audio_reactive_effects(
                    target_lights,
                    intensity,
                    audio_data,
                    light_count,
                    brightness_value
                )
            else:
                # Fallback: random color cycling
                self._apply_random_effects(target_lights, intensity)
            
            total_time = (time.time() - start_time) * 1000
            gen_time = (time.time() - gen_start) * 1000
            print(f"[HueBridge] ⏱️  COMPLETE: Total={total_time:.1f}ms, API calls={gen_time:.1f}ms")
            
            return True
            
        except Exception as e:
            error_time = (time.time() - start_time) * 1000
            print(f"[HueBridge] ❌ ERROR after {error_time:.1f}ms: {e}")
            return False
    
    def _apply_audio_reactive_effects(
        self,
        lights: List[str],
        intensity: float,
        audio_data: Dict[str, float],
        light_count: int,
        brightness_value: float = 0.5
    ) -> None:
        """
        Apply professional audio-reactive effects using AudioReactiveEngine.
        
        Args:
            lights: List of light names
            intensity: Brightness variation range (0.0 - 1.0)
            audio_data: Audio analysis data
            light_count: Number of lights to control
            brightness_value: Median brightness level (0.0 - 1.0)
        """
        # Generate optimized commands using the professional engine
        engine_start = time.time()
        commands = self._audio_engine.generate_light_commands(
            num_lights=light_count,
            audio_data=audio_data,
            brightness_range=intensity,
            median_brightness=brightness_value
        )
        engine_time = (time.time() - engine_start) * 1000
        print(f"[HueBridge] 🧠 Engine generated commands in {engine_time:.2f}ms")
        
        # Apply commands to each light
        api_start = time.time()
        for i, light_name in enumerate(lights):
            if i >= len(commands):
                break
            
            command = commands[i]
            
            # Get light ID for state tracking
            light_id = str(self.lights[light_name].light_id)
            
            # Store state in engine
            self._audio_engine.light_states[light_id] = {
                'last_color': command['hue'],
                'last_brightness': command['bri']
            }
            
            light_start = time.time()
            try:
                self.bridge.set_light(light_name, command)
                light_time = (time.time() - light_start) * 1000
                print(f"[HueBridge] 💡 Light '{light_name}' updated in {light_time:.2f}ms")
            except Exception as e:
                light_time = (time.time() - light_start) * 1000
                print(f"[HueBridge] ❌ Light '{light_name}' error after {light_time:.2f}ms: {e}")
        
        total_api_time = (time.time() - api_start) * 1000
        print(f"[HueBridge] 📡 All API calls completed in {total_api_time:.2f}ms")
    
    def _apply_random_effects(
        self,
        lights: List[str],
        intensity: float
    ) -> None:
        """
        Apply random color effects (fallback when no audio)
        
        Args:
            lights: List of light names
            intensity: Effect intensity (0.0 - 1.0)
        """
        transition_time = max(5, int(30 - (intensity * 20)))  # Slower transitions
        
        for light in lights:
            # Random hue
            hue = random.randint(0, 65535)
            
            # Brightness based on intensity
            brightness = int(100 + (intensity * 154))
            brightness = max(50, min(254, brightness))
            
            command = {
                'on': True,
                'hue': hue,
                'sat': 254,
                'bri': brightness,
                'transitiontime': transition_time
            }
            
            try:
                self.bridge.set_light(light, command)
            except:
                pass
    
    def is_party_mode_active(self) -> bool:
        """Check if party mode is currently active"""
        return self._party_mode_active
