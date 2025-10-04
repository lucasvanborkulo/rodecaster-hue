"""
Professional Audio-Reactive Engine for LED Light Shows
Inspired by LedFx and other professional audio visualization systems
"""

import numpy as np
from typing import Tuple, List, Optional
import colorsys
import time


class AudioReactiveEngine:
    """
    Advanced audio analysis and color generation engine.
    Converts audio frequencies into optimized color and brightness values.
    """
    
    def __init__(self):
        # Color mapping configuration
        self.color_palette = [
            (0, 1.0, 1.0),      # Red (HSV)
            (30, 1.0, 1.0),     # Orange
            (60, 1.0, 1.0),     # Yellow
            (120, 1.0, 1.0),    # Green
            (180, 1.0, 1.0),    # Cyan
            (240, 1.0, 1.0),    # Blue
            (280, 1.0, 1.0),    # Purple
            (320, 1.0, 1.0),    # Magenta
        ]
        
        # Per-light state tracking
        self.light_states = {}  # light_id -> {'last_color': hue, 'last_brightness': bri}
        
        # Beat detection state
        self.last_beat_time = 0.0
        self.beat_threshold = 1.3
        self.beat_history = []
        
    def hsv_to_hue_philips(self, h: float, s: float, v: float) -> Tuple[int, int]:
        """
        Convert HSV to Philips Hue format (hue: 0-65535, sat: 0-254, bri: 0-254)
        
        Args:
            h: Hue (0-360)
            s: Saturation (0-1)
            v: Value/Brightness (0-1)
            
        Returns:
            (hue, saturation) in Philips format. Brightness handled separately.
        """
        hue = int((h / 360.0) * 65535)
        sat = int(s * 254)
        return (hue, sat)
    
    def get_color_for_frequency(self, bass: float, mid: float, treble: float) -> Tuple[int, int]:
        """
        Map frequency bands to colors in a musically intuitive way.
        
        Bass -> Red/Orange (warm colors)
        Mid -> Yellow/Green (middle spectrum)
        Treble -> Cyan/Blue/Purple (cool colors)
        
        Args:
            bass: Bass intensity (0-1)
            mid: Mid intensity (0-1)
            treble: Treble intensity (0-1)
            
        Returns:
            (hue, saturation) in Philips format
        """
        # Normalize so they sum to 1.0
        total = bass + mid + treble
        if total < 0.01:
            # Silence - return red
            return self.hsv_to_hue_philips(0, 1.0, 1.0)
        
        bass_norm = bass / total
        mid_norm = mid / total
        treble_norm = treble / total
        
        # Map to hue spectrum
        # Bass: 0-60 (Red to Yellow)
        # Mid: 60-180 (Yellow to Cyan)
        # Treble: 180-280 (Cyan to Purple)
        
        hue = 0
        if bass_norm > mid_norm and bass_norm > treble_norm:
            # Bass dominant - warm colors (0-60 degrees)
            hue = bass_norm * 60
        elif mid_norm > treble_norm:
            # Mid dominant - green spectrum (60-180 degrees)
            hue = 60 + (mid_norm * 120)
        else:
            # Treble dominant - cool colors (180-280 degrees)
            hue = 180 + (treble_norm * 100)
        
        # Full saturation for vibrant colors
        return self.hsv_to_hue_philips(hue, 1.0, 1.0)
    
    def get_next_color_for_light(
        self, 
        light_id: str, 
        available_colors: List[Tuple[float, float, float]],
        other_light_colors: List[int]
    ) -> Tuple[int, int]:
        """
        Pick next color for a light ensuring:
        1. Different from last color
        2. Different from other lights
        
        Args:
            light_id: Unique light identifier
            available_colors: List of (H, S, V) colors to choose from
            other_light_colors: List of hue values already used by other lights
            
        Returns:
            (hue, saturation) in Philips format
        """
        # Get last color for this light
        last_color = self.light_states.get(light_id, {}).get('last_color', None)
        
        # Filter out last color and currently used colors
        filtered_colors = []
        for h, s, v in available_colors:
            hue_philips, sat_philips = self.hsv_to_hue_philips(h, s, v)
            
            # Check if different from last color
            if last_color is not None and abs(hue_philips - last_color) < 3000:
                continue
            
            # Check if different from other lights
            too_close = False
            for other_hue in other_light_colors:
                if abs(hue_philips - other_hue) < 3000:
                    too_close = True
                    break
            
            if not too_close:
                filtered_colors.append((hue_philips, sat_philips))
        
        # If we filtered everything out, use any color
        if not filtered_colors:
            h, s, v = available_colors[int(time.time() * 10) % len(available_colors)]
            hue_philips, sat_philips = self.hsv_to_hue_philips(h, s, v)
            filtered_colors = [(hue_philips, sat_philips)]
        
        # Pick random from filtered
        import random
        selected = random.choice(filtered_colors)
        
        # Store state
        if light_id not in self.light_states:
            self.light_states[light_id] = {}
        self.light_states[light_id]['last_color'] = selected[0]
        
        return selected
    
    def calculate_brightness(
        self,
        amplitude: float,
        bass: float,
        mid: float,
        treble: float,
        is_beat: bool,
        brightness_range: float,
        median_brightness: float = 0.5
    ) -> int:
        """
        Calculate optimal brightness based on audio features with configurable range.
        
        Args:
            amplitude: Overall amplitude (0-1)
            bass: Bass intensity (0-1)
            mid: Mid intensity (0-1)
            treble: Treble intensity (0-1)
            is_beat: Whether a beat is currently detected
            brightness_range: Range of brightness variation (0-1, controls min/max spread)
            median_brightness: Center point of brightness range (0-1, from brightness slider)
            
        Returns:
            Brightness value (0-254)
        """
        # Convert median to 0-254 scale
        median_value = int(median_brightness * 254)
        
        # Calculate range spread (0-254)
        # At range=1.0, can go full 0-254
        # At range=0.0, stays at median
        max_spread = int(brightness_range * 127)  # Max deviation from median
        
        if is_beat:
            # On beat: Go to upper bound of range
            target_brightness = median_value + max_spread
        else:
            # Between beats: Vary within range based on amplitude
            # Use logarithmic scaling for more pleasing transitions
            amplitude_log = np.log1p(amplitude * 10) / np.log1p(10)
            
            # Map amplitude to range around median
            # amplitude 0 -> median - max_spread
            # amplitude 1 -> median + max_spread
            deviation = int((amplitude_log * 2 - 1) * max_spread)
            target_brightness = median_value + deviation
            
            # Boost for frequency content
            freq_boost = max(bass, mid, treble)
            additional_boost = int(max_spread * 0.3 * freq_boost)
            target_brightness += additional_boost
        
        # Clamp to valid range
        return max(10, min(254, target_brightness))
    
    def detect_beat(self, amplitude: float, current_time: float) -> bool:
        """
        Enhanced beat detection with adaptive thresholding.
        
        Args:
            amplitude: Current amplitude (0-1)
            current_time: Current timestamp
            
        Returns:
            True if beat detected
        """
        # Add to history
        self.beat_history.append(amplitude)
        if len(self.beat_history) > 8:  # Keep last 8 samples
            self.beat_history.pop(0)
        
        # Calculate average
        if len(self.beat_history) < 3:
            return False
        
        avg_amplitude = np.mean(self.beat_history[:-1])  # Exclude current
        
        # Beat if current significantly exceeds average
        cooldown = 0.15  # 150ms minimum between beats
        if (amplitude > avg_amplitude * self.beat_threshold and
            amplitude > 0.2 and
            current_time - self.last_beat_time > cooldown):
            self.last_beat_time = current_time
            return True
        
        return False
    
    def generate_light_commands(
        self,
        num_lights: int,
        audio_data: dict,
        brightness_range: float,
        median_brightness: float = 0.5
    ) -> List[dict]:
        """
        Generate optimized light commands for all lights.
        
        Args:
            num_lights: Number of lights to control
            audio_data: Dict with 'amplitude', 'bass', 'mid', 'treble', 'beat_detected'
            brightness_range: Range of brightness variation (0-1, from slider 4/intensity)
            median_brightness: Center brightness (0-1, from slider 2/brightness)
            
        Returns:
            List of light command dicts with 'hue', 'sat', 'bri', 'transitiontime'
        """
        amplitude = audio_data.get('amplitude', 0.0)
        bass = audio_data.get('bass', 0.0)
        mid = audio_data.get('mid', 0.0)
        treble = audio_data.get('treble', 0.0)
        
        # Use external beat detection if available, otherwise detect ourselves
        is_beat = audio_data.get('beat_detected', False)
        if not is_beat:
            # Run our own beat detection as backup
            current_time = audio_data.get('time', time.time())
            is_beat = self.detect_beat(amplitude, current_time)
        
        commands = []
        used_hues = []
        
        for i in range(num_lights):
            light_id = str(i)
            
            if is_beat:
                # On beat: Random vibrant color from palette
                hue, sat = self.get_next_color_for_light(
                    light_id,
                    self.color_palette,
                    used_hues
                )
                used_hues.append(hue)
                transition = 0  # Instant
            else:
                # Between beats: Frequency-based color that changes constantly
                hue, sat = self.get_next_color_for_light(
                    light_id,
                    self.color_palette,
                    used_hues
                )
                used_hues.append(hue)
                transition = 1  # 100ms for smooth transitions
            
            # Calculate brightness
            brightness = self.calculate_brightness(
                amplitude, bass, mid, treble, is_beat, brightness_range, median_brightness
            )
            
            commands.append({
                'on': True,
                'hue': hue,
                'sat': sat,
                'bri': brightness,
                'transitiontime': transition
            })
        
        return commands
