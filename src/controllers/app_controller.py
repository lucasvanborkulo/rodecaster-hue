"""
Main Application Controller
Coordinates between Rodecaster MIDI, Hue Bridge, and GUI
"""

from typing import Optional
import threading
import time

from ..models.rodecaster_midi import MIDIRodecasterDevice, ConnectionStatus
from ..models.hue_bridge import HueBridge, HueConnectionStatus
from ..models.audio_analyzer import AudioAnalyzer, AudioData
from ..utils.config import Config


class AppController:
    """Main application controller - coordinates all components"""
    
    def __init__(self, config: Config):
        """
        Initialize application controller
        
        Args:
            config: Configuration manager instance
        """
        self.config = config
        
        # Initialize models
        self.rodecaster = MIDIRodecasterDevice()
        
        # Set CC mappings from config (convert lists to tuples if needed)
        cc_line_2 = config.get('midi_cc_line_2', (2, 15))
        cc_line_3 = config.get('midi_cc_line_3', (3, 15))
        cc_line_4 = config.get('midi_cc_line_4', (4, 15))
        
        # Convert to tuples if they're lists (from JSON)
        if isinstance(cc_line_2, list):
            cc_line_2 = tuple(cc_line_2)
        elif not isinstance(cc_line_2, tuple):
            cc_line_2 = (2, 15)  # Default
            
        if isinstance(cc_line_3, list):
            cc_line_3 = tuple(cc_line_3)
        elif not isinstance(cc_line_3, tuple):
            cc_line_3 = (3, 15)  # Default
            
        if isinstance(cc_line_4, list):
            cc_line_4 = tuple(cc_line_4)
        elif not isinstance(cc_line_4, tuple):
            cc_line_4 = (4, 15)  # Default
        
        self.rodecaster.set_cc_mappings(cc_line_2, cc_line_3, cc_line_4)
        
        # Load calibration
        calibration = config.get('calibration')
        if calibration:
            self.rodecaster.set_calibration(calibration)
        
        # Initialize Hue bridge with username if available
        hue_username = config.get('hue_username', '')
        self.hue = HueBridge(bridge_ip=config.hue_bridge_ip, username=hue_username)
        
        # Initialize audio analyzer
        self.audio_analyzer = AudioAnalyzer()
        
        # Load saved audio device if available
        saved_audio_device = config.get('audio_device_index')
        if saved_audio_device is not None:
            self.audio_analyzer.set_device(saved_audio_device)
        
        # Control flags
        self._running = False
        self._control_enabled = False  # Track if light control is enabled
        self._party_mode_intensity = 0.0  # Current party mode intensity (0.0-1.0)
        self._brightness_value = 0.5  # Current brightness slider value (0.0-1.0)
        self._update_thread: Optional[threading.Thread] = None
        self._audio_update_thread: Optional[threading.Thread] = None
        self._audio_update_active = False
        
        # Set up callbacks
        self.rodecaster.set_data_callback(self._on_slider_data)
        
        # UI callbacks (set by view)
        self.on_rodecaster_status_change: Optional[callable] = None
        self.on_hue_status_change: Optional[callable] = None
        self.on_slider_values_change: Optional[callable] = None
        self.on_party_mode_update: Optional[callable] = None  # For audio visualization
    
    def set_rodecaster_status_callback(self, callback: callable) -> None:
        """Set callback for Rodecaster status changes"""
        self.on_rodecaster_status_change = callback
        self.rodecaster.set_status_callback(
            lambda status, msg: callback(status, msg)
        )
    
    def set_hue_status_callback(self, callback: callable) -> None:
        """Set callback for Hue status changes"""
        self.on_hue_status_change = callback
        self.hue.set_status_callback(
            lambda status, msg: callback(status, msg)
        )
    
    def set_slider_values_callback(self, callback: callable) -> None:
        """Set callback for slider value changes"""
        self.on_slider_values_change = callback
    
    def set_party_mode_callback(self, callback: callable) -> None:
        """Set callback for party mode updates (audio visualization)"""
        self.on_party_mode_update = callback
    
    def connect_rodecaster(self) -> bool:
        """
        Connect to Rodecaster Pro
        
        Returns:
            True if connected successfully
        """
        return self.rodecaster.find_and_connect()
    
    def disconnect_rodecaster(self) -> None:
        """Disconnect from Rodecaster Pro"""
        self.rodecaster.disconnect()
    
    def connect_hue(self, bridge_ip: Optional[str] = None) -> bool:
        """
        Connect to Hue Bridge
        
        Args:
            bridge_ip: Optional bridge IP (uses config if not provided)
            
        Returns:
            True if connected successfully
        """
        if bridge_ip:
            self.config.hue_bridge_ip = bridge_ip
            self.hue.set_bridge_ip(bridge_ip)
        
        success = self.hue.connect()
        if success:
            # Set entertainment area if configured
            entertainment_area_id = self.config.get('entertainment_area_id')
            if entertainment_area_id:
                self.hue.set_entertainment_area(entertainment_area_id)
            
            # Save successful connection
            self.config.save()
        return success
    
    def disconnect_hue(self) -> None:
        """Disconnect from Hue Bridge"""
        self.hue.disconnect()
    
    def get_available_lights(self) -> list:
        """Get list of available Hue lights"""
        return self.hue.get_light_names()
    
    def set_entertainment_area(self, area_id: str) -> bool:
        """
        Set entertainment area to control
        
        Args:
            area_id: Entertainment area group ID
            
        Returns:
            True if area was set successfully
        """
        success = self.hue.set_entertainment_area(area_id)
        if success:
            self.config.set('entertainment_area_id', area_id)
            self.config.save()
        return success
    
    def get_entertainment_area_info(self) -> dict:
        """
        Get current entertainment area info
        
        Returns:
            Dict with area info
        """
        return self.hue.get_entertainment_area_info()
    
    def set_target_light(self, light_name: Optional[str]) -> None:
        """
        Set which light to control
        
        Args:
            light_name: Light name or None for all lights
        """
        self.config.hue_light_name = light_name
        self.config.save()
    
    def get_available_audio_devices(self) -> list:
        """
        Get list of available audio input devices
        
        Returns:
            List of device dicts
        """
        return self.audio_analyzer.get_available_devices()
    
    def set_audio_device(self, device_index: Optional[int]) -> None:
        """
        Set audio device for party mode
        
        Args:
            device_index: Device index or None for auto-detection
        """
        self.audio_analyzer.set_device(device_index)
        self.config.set('audio_device_index', device_index)
        self.config.save()
    
    def _on_slider_data(self, slider_2: int, slider_3: int, slider_4: int) -> None:
        """
        Handle slider data from Rodecaster
        
        Args:
            slider_2: Brightness slider value (0-127 raw MIDI)
            slider_3: Hue slider value (0-127 raw MIDI)
            slider_4: Party mode intensity slider value (0-127 raw MIDI)
        """
        # Get calibrated values (0-255)
        calibrated = self.rodecaster.get_calibrated_values()
        
        # Notify UI with calibrated values (always update UI)
        if self.on_slider_values_change:
            self.on_slider_values_change(*calibrated)
        
        # Update party mode intensity (slider 4) and brightness (slider 2)
        self._party_mode_intensity = calibrated[2] / 255.0  # Convert to 0.0-1.0
        self._brightness_value = calibrated[0] / 255.0  # Convert to 0.0-1.0
        
        # Only start audio analyzer if party mode is active (intensity > 0)
        if self._party_mode_intensity > 0.01:
            if not self.audio_analyzer.is_running():
                print("[AppController] Starting audio analyzer for party mode")
                self.audio_analyzer.start()
            
            # Get and send audio data for visualization
            audio_data = self.audio_analyzer.get_current_data()
            audio_dict = {
                'amplitude': audio_data.amplitude,
                'bass': audio_data.bass,
                'mid': audio_data.mid,
                'treble': audio_data.treble,
                'beat_detected': audio_data.beat_detected,
                'spectrum_freqs': audio_data.spectrum_freqs,
                'spectrum_mags': audio_data.spectrum_mags,
                'bpm': audio_data.bpm,
                'output_volume': audio_data.output_volume
            }
            
            # Notify UI with audio data for visualization
            if self.on_party_mode_update:
                self.on_party_mode_update(self._party_mode_intensity, audio_dict)
        else:
            # Party mode is off - stop audio analyzer to save CPU
            if self.audio_analyzer.is_running():
                print("[AppController] Stopping audio analyzer - party mode inactive")
                self.audio_analyzer.stop()
            
            # Send empty audio data to UI
            if self.on_party_mode_update:
                empty_audio = {
                    'amplitude': 0.0,
                    'bass': 0.0,
                    'mid': 0.0,
                    'treble': 0.0,
                    'beat_detected': False,
                    'spectrum_freqs': [],
                    'spectrum_mags': [],
                    'bpm': 0.0,
                    'output_volume': 0.0
                }
                self.on_party_mode_update(self._party_mode_intensity, empty_audio)
        
        # Update lights ONLY if control is enabled
        if self._control_enabled:
            # Check if party mode is active (slider 4 > ~0)
            if self._party_mode_intensity > 0.01:
                # Party mode is active - update lights with audio
                self.hue.party_mode_update(
                    intensity=self._party_mode_intensity,
                    audio_data=audio_dict,
                    light_name=self.config.hue_light_name
                )
            else:
                # Party mode is off, use normal control
                brightness_val = calibrated[0] if self.config.get('slider_2_enabled', True) else None
                hue_val = calibrated[1] if self.config.get('slider_3_enabled', True) else None
                
                if brightness_val is not None or hue_val is not None:
                    self.hue.update_lights(
                        brightness_slider=brightness_val,
                        hue_slider=hue_val,
                        light_name=self.config.hue_light_name,
                        brightness_threshold=self.config.get('brightness_threshold', 2),
                        hue_threshold=self.config.get('hue_threshold', 500),
                        transition_time=self.config.get('transition_time', 1)
                    )
    
    def _audio_update_loop(self) -> None:
        """
        Background thread that continuously updates lights based on audio.
        Runs at high frequency independent of MIDI updates.
        """
        print("[AppController] Audio update loop started")
        
        while self._audio_update_active:
            try:
                # Only update if party mode is active and control is enabled
                if self._control_enabled and self._party_mode_intensity > 0.01:
                    # Get latest audio data
                    audio_data = self.audio_analyzer.get_current_data()
                    audio_dict = {
                        'amplitude': audio_data.amplitude,
                        'bass': audio_data.bass,
                        'mid': audio_data.mid,
                        'treble': audio_data.treble,
                        'beat_detected': audio_data.beat_detected,
                        'spectrum_freqs': audio_data.spectrum_freqs,
                        'spectrum_mags': audio_data.spectrum_mags,
                        'bpm': audio_data.bpm,
                        'output_volume': audio_data.output_volume
                    }
                    
                    # Update lights (rate limiting handled inside party_mode_update)
                    self.hue.party_mode_update(
                        intensity=self._party_mode_intensity,
                        audio_data=audio_dict,
                        light_name=self.config.hue_light_name,
                        brightness_value=self._brightness_value
                    )
                
                # Small sleep to prevent CPU spinning (1ms = 1000 Hz max)
                # The rate limiter in party_mode_update will control actual update frequency
                time.sleep(0.001)
                
            except Exception as e:
                print(f"[AppController] Error in audio update loop: {e}")
                time.sleep(0.1)  # Back off on error
        
        print("[AppController] Audio update loop stopped")
    
    def start_calibration(self) -> bool:
        """
        Start calibration mode
        
        Returns:
            True if calibration started successfully
        """
        if not self.rodecaster.is_connected():
            return False
        
        return self.rodecaster.start_calibration(min_movement=30)
    
    def stop_calibration(self) -> bool:
        """
        Stop calibration and save results
        
        Returns:
            True if calibration successful
        """
        if not self.rodecaster.is_connected():
            return False
        
        calibration = self.rodecaster.stop_calibration()
        
        if calibration:
            # Save calibration to config
            self.config.set('calibration', calibration)
            
            # Save detected CC mappings
            if 'cc' in calibration.get('line_2', {}):
                self.config.set('midi_cc_line_2', calibration['line_2']['cc'])
            if 'cc' in calibration.get('line_3', {}):
                self.config.set('midi_cc_line_3', calibration['line_3']['cc'])
            if 'cc' in calibration.get('line_4', {}):
                self.config.set('midi_cc_line_4', calibration['line_4']['cc'])
            
            self.config.save()
            return True
        
        return False
    
    def get_calibration_status(self) -> Optional[dict]:
        """Get current calibration progress"""
        if not self.rodecaster.is_connected():
            return None
        
        return self.rodecaster.update_calibration_progress()
    
    def enable_control(self) -> None:
        """Enable light control from sliders"""
        self._control_enabled = True
        # Ensure polling is running
        if not self._running:
            self.start_polling()
        
        # Start audio update thread if not already running
        if not self._audio_update_active:
            self._audio_update_active = True
            self._audio_update_thread = threading.Thread(target=self._audio_update_loop, daemon=True)
            self._audio_update_thread.start()
            print("[AppController] Started audio update thread")
    
    def disable_control(self) -> None:
        """Disable light control from sliders"""
        self._control_enabled = False
        
        # Stop audio update thread
        if self._audio_update_active:
            self._audio_update_active = False
            if self._audio_update_thread:
                self._audio_update_thread.join(timeout=1.0)
            print("[AppController] Stopped audio update thread")
    
    def is_control_enabled(self) -> bool:
        """Check if control is enabled"""
        return self._control_enabled
    
    def start_polling(self) -> None:
        """Start polling MIDI data in background thread"""
        if self._running:
            return
        
        self._running = True
        self._update_thread = threading.Thread(target=self._polling_loop, daemon=True)
        self._update_thread.start()
    
    def _polling_loop(self) -> None:
        """Background thread to poll MIDI data"""
        while self._running:
            # Poll MIDI if connected or calibrating
            if self.rodecaster.status in (ConnectionStatus.CONNECTED, ConnectionStatus.CALIBRATING):
                self.rodecaster.poll_midi()
            time.sleep(0.01)  # 100Hz polling rate
    
    def start(self) -> bool:
        """
        Start the controller
        
        Returns:
            True if started successfully
        """
        if self._running:
            return True
        
        # Check connections
        if not self.rodecaster.is_connected():
            if not self.connect_rodecaster():
                return False
        
        if not self.hue.is_connected():
            if not self.connect_hue():
                return False
        
        # Start polling
        self.start_polling()
        
        return True
    
    def stop(self) -> None:
        """Stop the controller"""
        self._running = False
        self._audio_update_active = False
        
        if self._update_thread and self._update_thread.is_alive():
            self._update_thread.join(timeout=1.0)
        
        if self._audio_update_thread and self._audio_update_thread.is_alive():
            self._audio_update_thread.join(timeout=1.0)
    
    def cleanup(self) -> None:
        """Clean up resources"""
        self.stop()
        
        # Stop audio analyzer
        if self.audio_analyzer.is_running():
            self.audio_analyzer.stop()
        
        self.disconnect_rodecaster()
        self.disconnect_hue()
        self.rodecaster.cleanup()
        self.config.save()
    
    def is_running(self) -> bool:
        """Check if controller is running"""
        return self._running
    
    def get_status_summary(self) -> dict:
        """
        Get summary of current status
        
        Returns:
            Dict with status information
        """
        return {
            'rodecaster_connected': self.rodecaster.is_connected(),
            'hue_connected': self.hue.is_connected(),
            'running': self._running,
            'slider_values': self.rodecaster.get_slider_values(),
            'hue_state': self.hue.get_current_state()
        }
