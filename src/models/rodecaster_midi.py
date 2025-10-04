"""
MIDI Rodecaster Pro Device Handler
Manages MIDI communication with Rodecaster Pro
"""

import pygame
import pygame.midi
from typing import Optional, Callable, Dict, Tuple
from enum import Enum
import time


class ConnectionStatus(Enum):
    """Device connection status"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    CALIBRATING = "calibrating"
    ERROR = "error"


class MIDIRodecasterDevice:
    """Handles MIDI communication with Rodecaster Pro"""
    
    # Default (channel, CC) mappings - will be detected during calibration
    DEFAULT_CC_LINE_2 = (2, 15)  # Brightness control (Channel 2, CC 15)
    DEFAULT_CC_LINE_3 = (3, 15)  # Color control (Channel 3, CC 15)
    DEFAULT_CC_LINE_4 = (4, 15)  # Reserved (Channel 4, CC 15)
    
    def __init__(self):
        """Initialize MIDI Rodecaster device handler"""
        self.midi_input: Optional[pygame.midi.Input] = None
        self.device_id: Optional[int] = None
        self.status = ConnectionStatus.DISCONNECTED
        
        # CC mappings as (channel, cc_num) tuples
        self.cc_line_2 = self.DEFAULT_CC_LINE_2
        self.cc_line_3 = self.DEFAULT_CC_LINE_3
        self.cc_line_4 = self.DEFAULT_CC_LINE_4
        
        # Raw slider values (0-127 MIDI range)
        self.slider_2 = 0
        self.slider_3 = 0
        self.slider_4 = 0
        
        # Calibration values (min, max for each slider)
        self.calibration = {
            'line_2': {'min': 0, 'max': 127},
            'line_3': {'min': 0, 'max': 127},
            'line_4': {'min': 0, 'max': 127}
        }
        
        # Callbacks
        self._data_callback: Optional[Callable[[int, int, int], None]] = None
        self._status_callback: Optional[Callable[[ConnectionStatus, str], None]] = None
        
        # Track last seen values for change detection
        self._last_values = {self.cc_line_2: 0, self.cc_line_3: 0, self.cc_line_4: 0}
        
        # Initialize pygame MIDI
        pygame.midi.init()
    
    def set_data_callback(self, callback: Callable[[int, int, int], None]) -> None:
        """Set callback for when slider data changes"""
        self._data_callback = callback
    
    def set_status_callback(self, callback: Callable[[ConnectionStatus, str], None]) -> None:
        """Set callback for status changes"""
        self._status_callback = callback
    
    def _update_status(self, status: ConnectionStatus, message: str = "") -> None:
        """Update connection status and notify callback"""
        self.status = status
        if self._status_callback:
            self._status_callback(status, message)
    
    def set_cc_mappings(self, line_2: tuple, line_3: tuple, line_4: tuple) -> None:
        """Set custom (channel, CC) mappings"""
        self.cc_line_2 = line_2
        self.cc_line_3 = line_3
        self.cc_line_4 = line_4
        self._last_values = {line_2: 0, line_3: 0, line_4: 0}
    
    def set_calibration(self, calibration: Dict) -> None:
        """Set calibration values (converts lists from JSON to tuples)"""
        # Convert 'cc' fields from lists to tuples if needed
        if calibration:
            for line_key in ['line_2', 'line_3', 'line_4']:
                if line_key in calibration and 'cc' in calibration[line_key]:
                    cc_val = calibration[line_key]['cc']
                    if isinstance(cc_val, list):
                        calibration[line_key]['cc'] = tuple(cc_val)
        
        self.calibration = calibration
    
    def get_calibration(self) -> Dict:
        """Get current calibration values"""
        return self.calibration.copy()
    
    def find_and_connect(self, retry_count: int = 3) -> bool:
        """Find and connect to Rodecaster Pro MIDI device with retry logic"""
        for attempt in range(retry_count):
            try:
                self._update_status(ConnectionStatus.CONNECTING, f"Searching for Rodecaster Pro MIDI... (Attempt {attempt + 1}/{retry_count})")
                
                # Reinitialize pygame.midi to refresh device list
                try:
                    pygame.midi.quit()
                    time.sleep(0.2)  # Brief pause to allow system to update
                    pygame.midi.init()
                except:
                    pass  # May fail if not initialized yet
                
                device_count = pygame.midi.get_count()
                
                if device_count == 0:
                    if attempt < retry_count - 1:
                        time.sleep(0.5)  # Wait before retry
                        continue
                    self._update_status(
                        ConnectionStatus.ERROR,
                        "No MIDI devices found. Enable MIDI on Rodecaster."
                    )
                    return False
                
                # Find Rodecaster MIDI input
                rodecaster_id = None
                for i in range(device_count):
                    info = pygame.midi.get_device_info(i)
                    # info = (interf, name, input, output, opened)
                    if info[2]:  # is_input
                        device_name = info[1].decode()
                        if "rodecaster" in device_name.lower():
                            rodecaster_id = i
                            break
                
                if rodecaster_id is None:
                    # No Rodecaster found, use first available input
                    for i in range(device_count):
                        info = pygame.midi.get_device_info(i)
                        if info[2]:  # is_input
                            rodecaster_id = i
                            break
                
                if rodecaster_id is None:
                    if attempt < retry_count - 1:
                        time.sleep(0.5)  # Wait before retry
                        continue
                    self._update_status(
                        ConnectionStatus.ERROR,
                        "No MIDI input devices available"
                    )
                    return False
                
                # Open MIDI input
                self.device_id = rodecaster_id
                self.midi_input = pygame.midi.Input(rodecaster_id)
                
                device_info = pygame.midi.get_device_info(rodecaster_id)
                device_name = device_info[1].decode()
                
                self._update_status(
                    ConnectionStatus.CONNECTED,
                    f"Connected to {device_name}"
                )
                return True
                
            except Exception as e:
                if attempt < retry_count - 1:
                    time.sleep(0.5)  # Wait before retry
                    continue
                self._update_status(ConnectionStatus.ERROR, f"Connection error: {str(e)}")
                return False
        
        return False
    
    def disconnect(self) -> None:
        """Disconnect from MIDI device"""
        if self.midi_input:
            try:
                self.midi_input.close()
            except Exception as e:
                print(f"[MIDI] Error closing device: {e}")
            finally:
                self.midi_input = None
        
        self.device_id = None
        self._update_status(ConnectionStatus.DISCONNECTED, "Disconnected")
    
    def poll_midi(self) -> bool:
        """
        Poll for MIDI messages and update slider values
        
        Returns:
            True if new data was received
        """
        if not self.midi_input:
            return False
        
        try:
            if self.midi_input.poll():
                midi_events = self.midi_input.read(10)
                data_changed = False
                
                for event in midi_events:
                    # event = [[status, data1, data2, data3], timestamp]
                    status = event[0][0]
                    cc_num = event[0][1]
                    cc_val = event[0][2]
                    
                    # Control Change messages (0xB0-0xBF)
                    if 176 <= status <= 191:
                        # Extract MIDI channel
                        channel = (status & 0x0F) + 1
                        cc_key = (channel, cc_num)
                        
                        # If calibrating, update calibration data
                        if hasattr(self, '_calibration_active') and self._calibration_active:
                            detected_ccs = self._detected_ccs
                            slider_assignments = self._slider_assignments
                            assignment_order = self._assignment_order
                            min_movement = self._min_movement
                            
                            # Initialize tracking for new CC
                            if cc_key not in detected_ccs:
                                detected_ccs[cc_key] = {
                                    'min': cc_val,
                                    'max': cc_val,
                                    'range': 0,
                                    'current': cc_val,
                                    'moved': False,
                                    'channel': channel,
                                    'cc_num': cc_num
                                }
                            else:
                                # Update min/max
                                detected_ccs[cc_key]['min'] = min(detected_ccs[cc_key]['min'], cc_val)
                                detected_ccs[cc_key]['max'] = max(detected_ccs[cc_key]['max'], cc_val)
                                detected_ccs[cc_key]['current'] = cc_val
                                
                                # Calculate range moved
                                range_moved = detected_ccs[cc_key]['max'] - detected_ccs[cc_key]['min']
                                detected_ccs[cc_key]['range'] = range_moved
                                
                                # Mark as moved if range is sufficient
                                if range_moved >= min_movement and not detected_ccs[cc_key]['moved']:
                                    detected_ccs[cc_key]['moved'] = True
                                    
                                    # Assign to next available slider slot (only if not already assigned)
                                    if cc_key not in assignment_order:
                                        assignment_order.append(cc_key)
                                        
                                        # Assign based on order (first moved = line_2, etc.)
                                        if len(assignment_order) == 1:
                                            slider_assignments['line_2'] = cc_key
                                            print(f"[CALIBRATION] Slider 1 detected: Channel {channel}, CC#{cc_num}")
                                        elif len(assignment_order) == 2:
                                            slider_assignments['line_3'] = cc_key
                                            print(f"[CALIBRATION] Slider 2 detected: Channel {channel}, CC#{cc_num}")
                                        elif len(assignment_order) == 3:
                                            slider_assignments['line_4'] = cc_key
                                            print(f"[CALIBRATION] Slider 3 detected: Channel {channel}, CC#{cc_num}")
                            
                            # Also update slider values during calibration for live preview
                            # Check if this CC has been assigned yet
                            if 'line_2' in slider_assignments and cc_key == slider_assignments['line_2']:
                                if self.slider_2 != cc_val:
                                    self.slider_2 = cc_val
                                    data_changed = True
                            elif 'line_3' in slider_assignments and cc_key == slider_assignments['line_3']:
                                if self.slider_3 != cc_val:
                                    self.slider_3 = cc_val
                                    data_changed = True
                            elif 'line_4' in slider_assignments and cc_key == slider_assignments['line_4']:
                                if self.slider_4 != cc_val:
                                    self.slider_4 = cc_val
                                    data_changed = True
                        
                        # Normal operation - update slider values
                        else:
                            if cc_key == self.cc_line_2:
                                if self.slider_2 != cc_val:
                                    self.slider_2 = cc_val
                                    data_changed = True
                            elif cc_key == self.cc_line_3:
                                if self.slider_3 != cc_val:
                                    self.slider_3 = cc_val
                                    data_changed = True
                            elif cc_key == self.cc_line_4:
                                if self.slider_4 != cc_val:
                                    self.slider_4 = cc_val
                                    data_changed = True
                
                # Notify callback if data changed
                if data_changed and self._data_callback:
                    self._data_callback(self.slider_2, self.slider_3, self.slider_4)
                
                        
                return data_changed
            
        except pygame.error as e:
            # Handle invalid device ID or connection errors
            error_msg = str(e)
            if "invalid device id" in error_msg.lower() or "portmidi" in error_msg.lower():
                print(f"[MIDI] Device disconnected: {error_msg}")
                self.disconnect()
                return False
            else:
                print(f"[MIDI] Poll error: {e}")
                return False
        except Exception as e:
            print(f"[MIDI] Unexpected error in poll_midi: {e}")
            return False
        
        return False
    
    def get_slider_values(self) -> Tuple[int, int, int]:
        """Get current slider values (raw 0-127)"""
        return (self.slider_2, self.slider_3, self.slider_4)
    
    def get_calibrated_values(self) -> Tuple[int, int, int]:
        """
        Get calibrated slider values mapped to 0-255 range
        
        Returns:
            Tuple of (slider_2, slider_3, slider_4) in 0-255 range
        """
        def calibrate(value: int, line_key: str) -> int:
            cal = self.calibration[line_key]
            min_val = cal['min']
            max_val = cal['max']
            
            # Clamp to calibrated range
            clamped = max(min_val, min(max_val, value))
            
            # Map to 0-255
            if max_val > min_val:
                normalized = (clamped - min_val) / (max_val - min_val)
                return int(normalized * 255)
            return 0
        
        return (
            calibrate(self.slider_2, 'line_2'),
            calibrate(self.slider_3, 'line_3'),
            calibrate(self.slider_4, 'line_4')
        )
    
    def start_calibration(self, timeout: float = 15.0, min_movement: int = 30, progress_callback: Optional[Callable[[dict], None]] = None) -> Dict:
        """
        Start calibration wizard - dynamically detects which CC is which slider
        
        The calibration:
        - Detects sliders based on movement order (first moved = Line 2, etc.)
        - Records the minimum and maximum values reached by each slider
        - User clicks "Stop Calibration" when done
        
        Args:
            timeout: Maximum time in seconds (can stop early)
            min_movement: Minimum range of movement required for each slider
            progress_callback: Optional callback(status_dict) called with progress updates
            
        Returns:
            Calibration dict with min/max values and CC mappings, or None if failed
        """
        self._update_status(ConnectionStatus.CALIBRATING, "Calibrating... Move sliders now")
        
        # Track ALL detected CC controllers by (channel, cc_num) tuple
        detected_ccs = {}  # (channel, cc_num) -> {'min': val, 'max': val, 'range': val, 'current': val}
        slider_assignments = {}  # 'line_2', 'line_3', 'line_4' -> (channel, cc_num)
        assignment_order = []  # Track which slider was moved first
        
        # Store in instance for stop_calibration to access
        self._calibration_active = True
        self._detected_ccs = detected_ccs
        self._slider_assignments = slider_assignments
        self._assignment_order = assignment_order
        self._min_movement = min_movement
        
        return True  # Calibration started successfully
    
    def stop_calibration(self) -> Optional[Dict]:
        """
        Stop calibration and finalize detected sliders
        
        Returns:
            Calibration dict if successful, None if failed
        """
        if not hasattr(self, '_calibration_active') or not self._calibration_active:
            return None
        
        self._calibration_active = False
        
        detected_ccs = self._detected_ccs
        slider_assignments = self._slider_assignments
        assignment_order = self._assignment_order
        min_movement = self._min_movement
        
        # Check if we have enough detected sliders
        # Success if all 3 sliders are assigned (regardless of 'moved' flag)
        if len(slider_assignments) == 3:
            # Success! Save CC mappings and calibration
            self.cc_line_2 = slider_assignments['line_2']
            self.cc_line_3 = slider_assignments['line_3']
            self.cc_line_4 = slider_assignments['line_4']
            
            # Update slider values with current positions from detected CCs
            self.slider_2 = detected_ccs[self.cc_line_2]['current']
            self.slider_3 = detected_ccs[self.cc_line_3]['current']
            self.slider_4 = detected_ccs[self.cc_line_4]['current']
            
            self.calibration = {
                'line_2': {
                    'min': detected_ccs[self.cc_line_2]['min'],
                    'max': detected_ccs[self.cc_line_2]['max'],
                    'cc': self.cc_line_2
                },
                'line_3': {
                    'min': detected_ccs[self.cc_line_3]['min'],
                    'max': detected_ccs[self.cc_line_3]['max'],
                    'cc': self.cc_line_3
                },
                'line_4': {
                    'min': detected_ccs[self.cc_line_4]['min'],
                    'max': detected_ccs[self.cc_line_4]['max'],
                    'cc': self.cc_line_4
                }
            }
            
            self._update_status(ConnectionStatus.CONNECTED, 
                f"Calibration complete! Line 2=CH{self.cc_line_2[0]} CC#{self.cc_line_2[1]}, Line 3=CH{self.cc_line_3[0]} CC#{self.cc_line_3[1]}, Line 4=CH{self.cc_line_4[0]} CC#{self.cc_line_4[1]}")
            
            # Clean up
            del self._detected_ccs
            del self._slider_assignments
            del self._assignment_order
            del self._min_movement
            
            return self.calibration
        
        # Partial or failed
        if len(slider_assignments) > 0:
            # Partial success - save what we have
            partial_calibration = {}
            
            for slider_name, cc_key in slider_assignments.items():
                if slider_name == 'line_2':
                    self.cc_line_2 = cc_key
                    self.slider_2 = detected_ccs[cc_key]['current']
                elif slider_name == 'line_3':
                    self.cc_line_3 = cc_key
                    self.slider_3 = detected_ccs[cc_key]['current']
                elif slider_name == 'line_4':
                    self.cc_line_4 = cc_key
                    self.slider_4 = detected_ccs[cc_key]['current']
                
                partial_calibration[slider_name] = {
                    'min': detected_ccs[cc_key]['min'],
                    'max': detected_ccs[cc_key]['max'],
                    'cc': cc_key
                }
            
            # Fill in missing slots with defaults
            if 'line_2' not in partial_calibration:
                partial_calibration['line_2'] = self.calibration['line_2']
            if 'line_3' not in partial_calibration:
                partial_calibration['line_3'] = self.calibration['line_3']
            if 'line_4' not in partial_calibration:
                partial_calibration['line_4'] = self.calibration['line_4']
            
            self.calibration = partial_calibration
            
            detected_count = len(slider_assignments)
            self._update_status(ConnectionStatus.CONNECTED, 
                f"Partial calibration - detected {detected_count}/3 sliders")
            
            # Clean up
            del self._detected_ccs
            del self._slider_assignments
            del self._assignment_order
            del self._min_movement
            
            return self.calibration
        
        # Complete failure
        self._update_status(ConnectionStatus.ERROR, "Calibration failed - no slider movement detected")
        
        # Clean up
        if hasattr(self, '_detected_ccs'):
            del self._detected_ccs
        if hasattr(self, '_slider_assignments'):
            del self._slider_assignments
        if hasattr(self, '_assignment_order'):
            del self._assignment_order
        if hasattr(self, '_min_movement'):
            del self._min_movement
        
        return None
    
    def update_calibration_progress(self) -> Optional[dict]:
        """
        Update calibration progress during active calibration
        Called periodically by polling loop
        
        Returns:
            Status dict for UI updates, or None if not calibrating
        """
        if not hasattr(self, '_calibration_active') or not self._calibration_active:
            return None
        
        detected_ccs = self._detected_ccs
        slider_assignments = self._slider_assignments
        
        # Build status for UI
        status = {
            'sliders': []
        }
        
        # Add detected sliders in order
        for i, slider_name in enumerate(['line_2', 'line_3', 'line_4'], 1):
            if slider_name in slider_assignments:
                cc_key = slider_assignments[slider_name]
                cc_data = detected_ccs[cc_key]
                status['sliders'].append({
                    'number': i,
                    'name': f"Slider {i}",
                    'moved': cc_data['moved'],
                    'range': cc_data['range'],
                    'current': cc_data['current'],
                    'min': cc_data['min'],
                    'max': cc_data['max'],
                    'channel': cc_data['channel'],
                    'cc_num': cc_data['cc_num']
                })
            else:
                # Placeholder for undetected slider
                status['sliders'].append({
                    'number': i,
                    'name': f"Slider {i}",
                    'moved': False,
                    'range': 0,
                    'current': None,
                    'min': None,
                    'max': None,
                    'channel': None,
                    'cc_num': None
                })
        
        return status
        """
        Start calibration wizard - dynamically detects which CC is which slider
        
        The calibration:
        - Detects sliders based on movement order (first moved = Line 2, etc.)
        - Records the minimum and maximum values reached by each slider
        - Sets those as the calibrated range (no need to reach absolute 0/127)
        - Completes when all 3 sliders have moved at least min_movement range
        
        Args:
            timeout: Time in seconds to complete calibration
            min_movement: Minimum range of movement required for each slider
            progress_callback: Optional callback(status_dict) called with progress updates
            
        Returns:
            Calibration dict with min/max values and CC mappings, or None if failed
        """
        self._update_status(ConnectionStatus.CALIBRATING, "Starting calibration...")
        
        # Track ALL detected CC controllers by (channel, cc_num) tuple
        detected_ccs = {}  # (channel, cc_num) -> {'min': val, 'max': val, 'range': val, 'current': val}
        slider_assignments = {}  # 'line_2', 'line_3', 'line_4' -> (channel, cc_num)
        assignment_order = []  # Track which slider was moved first
        
        start_time = time.time()
        last_update = 0
        
        while (time.time() - start_time) < timeout:
            if not self.midi_input:
                break
            
            # Poll MIDI
            if self.midi_input.poll():
                midi_events = self.midi_input.read(10)
                
                for event in midi_events:
                    status = event[0][0]
                    cc_num = event[0][1]
                    cc_val = event[0][2]
                    
                    # Debug: Print ALL MIDI messages
                    print(f"[MIDI RAW] Status: {status}, CC: {cc_num}, Value: {cc_val}")
                    
                    # Only track CC messages (Control Change on channel 1)
                    if 176 <= status <= 191:
                        # Extract MIDI channel (1-16)
                        channel = (status & 0x0F) + 1
                        cc_key = (channel, cc_num)  # Use (channel, cc) as unique identifier
                        
                        # Initialize tracking for new CC
                        if cc_key not in detected_ccs:
                            detected_ccs[cc_key] = {
                                'min': cc_val,
                                'max': cc_val,
                                'range': 0,
                                'current': cc_val,
                                'moved': False,
                                'channel': channel,
                                'cc_num': cc_num
                            }
                        else:
                            # Update min/max
                            detected_ccs[cc_key]['min'] = min(detected_ccs[cc_key]['min'], cc_val)
                            detected_ccs[cc_key]['max'] = max(detected_ccs[cc_key]['max'], cc_val)
                            detected_ccs[cc_key]['current'] = cc_val
                            
                            # Calculate range moved
                            range_moved = detected_ccs[cc_key]['max'] - detected_ccs[cc_key]['min']
                            detected_ccs[cc_key]['range'] = range_moved
                            
                            # Mark as moved if range is sufficient
                            if range_moved >= min_movement and not detected_ccs[cc_key]['moved']:
                                detected_ccs[cc_key]['moved'] = True
                                
                                # Assign to next available slider slot (only if not already assigned)
                                if cc_key not in assignment_order:
                                    assignment_order.append(cc_key)
                                    
                                    # Assign based on order (first moved = line_2, etc.)
                                    if len(assignment_order) == 1:
                                        slider_assignments['line_2'] = cc_key
                                        print(f"[CALIBRATION] Slider 1 detected: Channel {channel}, CC#{cc_num}")
                                    elif len(assignment_order) == 2:
                                        slider_assignments['line_3'] = cc_key
                                        print(f"[CALIBRATION] Slider 2 detected: Channel {channel}, CC#{cc_num}")
                                    elif len(assignment_order) == 3:
                                        slider_assignments['line_4'] = cc_key
                                        print(f"[CALIBRATION] Slider 3 detected: Channel {channel}, CC#{cc_num}")
            
            # Send progress update every 0.5 seconds
            current_time = time.time()
            if progress_callback and (current_time - last_update) >= 0.5:
                elapsed = current_time - start_time
                remaining = timeout - elapsed
                
                # Build status for UI
                status = {
                    'time_remaining': remaining,
                    'sliders': []
                }
                
                # Debug: print current state
                print(f"[CALIBRATION] Assignment order: {assignment_order}")
                print(f"[CALIBRATION] Slider assignments: {slider_assignments}")
                print(f"[CALIBRATION] Detected CCs: {list(detected_ccs.keys())}")
                
                # Add detected sliders in order
                for i, slider_name in enumerate(['line_2', 'line_3', 'line_4'], 1):
                    if slider_name in slider_assignments:
                        cc = slider_assignments[slider_name]
                        cc_data = detected_ccs[cc]
                        status['sliders'].append({
                            'number': i,
                            'name': f"Slider {i}",
                            'moved': cc_data['moved'],
                            'range': cc_data['range'],
                            'current': cc_data['current'],
                            'min': cc_data['min'],
                            'max': cc_data['max'],
                            'cc_num': cc
                        })
                        print(f"[CALIBRATION] Slider {i} (line={slider_name}): CC#{cc}, value={cc_data['current']}, range={cc_data['range']}")
                    else:
                        # Placeholder for undetected slider
                        status['sliders'].append({
                            'number': i,
                            'name': f"Slider {i}",
                            'moved': False,
                            'range': 0,
                            'current': None,
                            'min': None,
                            'max': None,
                            'cc_num': None
                        })
                        print(f"[CALIBRATION] Slider {i} (line={slider_name}): Not detected yet")
                
                progress_callback(status)
                last_update = current_time
            
            # Check if all 3 sliders moved sufficiently
            if len(slider_assignments) == 3 and all(detected_ccs[cc]['moved'] for cc in slider_assignments.values()):
                # Success! Save CC mappings and calibration
                self.cc_line_2 = slider_assignments['line_2']
                self.cc_line_3 = slider_assignments['line_3']
                self.cc_line_4 = slider_assignments['line_4']
                
                # Update slider values with current positions from detected CCs
                self.slider_2 = detected_ccs[self.cc_line_2]['current']
                self.slider_3 = detected_ccs[self.cc_line_3]['current']
                self.slider_4 = detected_ccs[self.cc_line_4]['current']
                
                self.calibration = {
                    'line_2': {
                        'min': detected_ccs[self.cc_line_2]['min'],
                        'max': detected_ccs[self.cc_line_2]['max'],
                        'cc': self.cc_line_2
                    },
                    'line_3': {
                        'min': detected_ccs[self.cc_line_3]['min'],
                        'max': detected_ccs[self.cc_line_3]['max'],
                        'cc': self.cc_line_3
                    },
                    'line_4': {
                        'min': detected_ccs[self.cc_line_4]['min'],
                        'max': detected_ccs[self.cc_line_4]['max'],
                        'cc': self.cc_line_4
                    }
                }
                
                self._update_status(ConnectionStatus.CONNECTED, 
                    f"Calibration complete! Line 2=CH{self.cc_line_2[0]} CC#{self.cc_line_2[1]}, Line 3=CH{self.cc_line_3[0]} CC#{self.cc_line_3[1]}, Line 4=CH{self.cc_line_4[0]} CC#{self.cc_line_4[1]}")
                return self.calibration
            
            time.sleep(0.01)
        
        # Timeout - check for partial success
        if len(slider_assignments) > 0:
            # Save what we detected
            partial_calibration = {}
            
            for slider_name, cc_num in slider_assignments.items():
                if slider_name == 'line_2':
                    self.cc_line_2 = cc_num
                    self.slider_2 = detected_ccs[cc_num]['current']
                elif slider_name == 'line_3':
                    self.cc_line_3 = cc_num
                    self.slider_3 = detected_ccs[cc_num]['current']
                elif slider_name == 'line_4':
                    self.cc_line_4 = cc_num
                    self.slider_4 = detected_ccs[cc_num]['current']
                
                partial_calibration[slider_name] = {
                    'min': detected_ccs[cc_num]['min'],
                    'max': detected_ccs[cc_num]['max'],
                    'cc': cc_num
                }
            
            # Fill in missing slots with defaults
            if 'line_2' not in partial_calibration:
                partial_calibration['line_2'] = self.calibration['line_2']
            if 'line_3' not in partial_calibration:
                partial_calibration['line_3'] = self.calibration['line_3']
            if 'line_4' not in partial_calibration:
                partial_calibration['line_4'] = self.calibration['line_4']
            
            self.calibration = partial_calibration
            
            detected_count = len(slider_assignments)
            self._update_status(ConnectionStatus.CONNECTED, 
                f"Partial calibration - detected {detected_count}/3 sliders")
            return self.calibration
        
        # Complete failure
        self._update_status(ConnectionStatus.ERROR, "Calibration failed - no slider movement detected")
        return None
    
    def is_connected(self) -> bool:
        """Check if device is connected"""
        return self.status in (ConnectionStatus.CONNECTED, ConnectionStatus.CALIBRATING)
    
    def cleanup(self) -> None:
        """Clean up MIDI resources"""
        self.disconnect()
        try:
            pygame.midi.quit()
        except:
            pass
