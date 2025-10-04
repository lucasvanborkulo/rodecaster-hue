"""
Audio Analyzer for Party Mode
Captures and analyzes system audio for generating lighting effects using WASAPI loopback
"""

import pyaudiowpatch as pyaudio  # Use wpatch for WASAPI loopback support
import numpy as np
import threading
import time
from typing import Optional, Callable
from dataclasses import dataclass


@dataclass
class AudioData:
    """Audio analysis data"""
    amplitude: float  # Overall volume (0.0 - 1.0)
    bass: float  # Bass intensity (0.0 - 1.0)
    mid: float  # Mid-range intensity (0.0 - 1.0)
    treble: float  # Treble intensity (0.0 - 1.0)
    beat_detected: bool  # True if a beat/transient was detected
    spectrum_freqs: Optional[np.ndarray] = None  # Frequency bins
    spectrum_mags: Optional[np.ndarray] = None  # Magnitude for each bin
    bpm: Optional[float] = None  # Detected BPM (beats per minute)
    output_volume: Optional[float] = None  # Output device volume (0.0 - 1.0)
    

class AudioAnalyzer:
    """Analyzes system audio for party mode effects"""
    
    # Audio configuration
    RATE = 44100  # Sample rate
    CHUNK = 1024  # Smaller buffer for lower latency (was 2048)
    CHANNELS = 2  # Stereo
    
    # Frequency ranges for analysis
    BASS_RANGE = (20, 250)  # Hz
    MID_RANGE = (250, 2000)  # Hz
    TREBLE_RANGE = (2000, 8000)  # Hz
    
    def __init__(self):
        """Initialize audio analyzer"""
        self.pyaudio: Optional[pyaudio.PyAudio] = None
        self.stream: Optional[pyaudio.Stream] = None
        self.output_stream: Optional[pyaudio.Stream] = None  # For output monitoring
        self.running = False
        self.analyze_thread: Optional[threading.Thread] = None
        self.selected_device_index: Optional[int] = None  # User-selected device
        self._actual_rate = self.RATE  # Actual sample rate being used (may differ from RATE)
        
        # Audio data
        self.current_data = AudioData(
            amplitude=0.0,
            bass=0.0,
            mid=0.0,
            treble=0.0,
            beat_detected=False,
            spectrum_freqs=None,
            spectrum_mags=None,
            bpm=None,
            output_volume=None
        )
        
        # Spectrum data for visualization
        self._spectrum_freqs: Optional[np.ndarray] = None
        self._spectrum_mags: Optional[np.ndarray] = None
        
        # Beat detection (optimized for all BPM ranges)
        self._last_amplitude = 0.0
        self._beat_threshold = 1.25  # Lower threshold for better sensitivity (was 1.3)
        self._beat_cooldown = 0.15  # 150ms = supports up to 400 BPM (was 0.2s)
        self._last_beat_time = 0.0
        self._amplitude_history = []  # Track amplitude history for better detection
        self._max_history_length = 8  # Shorter history for faster response (was 10)
        
        # BPM detection
        self._beat_times = []  # Timestamps of detected beats
        self._max_beat_history = 16  # Keep last 16 beats for BPM calculation
        self._bpm = None
        self._bpm_update_interval = 2.0  # Update BPM every 2 seconds
        self._last_bpm_update = 0.0
        
        # Output volume monitoring
        self._output_volume = 0.0
        
        # Callback
        self._data_callback: Optional[Callable[[AudioData], None]] = None
    
    def set_data_callback(self, callback: Callable[[AudioData], None]) -> None:
        """Set callback for audio data updates"""
        self._data_callback = callback
    
    def get_available_devices(self) -> list:
        """
        Get list of available audio OUTPUT devices (speakers, headphones)
        These will be used with loopback capture to monitor computer audio
        
        Returns:
            List of dicts with 'index', 'name', 'channels', 'default' keys
        """
        devices = []
        
        try:
            if not self.pyaudio:
                temp_audio = pyaudio.PyAudio()
            else:
                temp_audio = self.pyaudio
            
            try:
                default_output = temp_audio.get_default_output_device_info()
                default_index = default_output['index']
            except:
                default_index = None
            
            for i in range(temp_audio.get_device_count()):
                try:
                    info = temp_audio.get_device_info_by_index(i)
                    name = info.get('name', 'Unknown')
                    
                    # Only include OUTPUT devices (speakers, headphones)
                    if info.get('maxOutputChannels', 0) > 0:
                        devices.append({
                            'index': i,
                            'name': name,
                            'channels': info.get('maxOutputChannels', 0),
                            'default': (i == default_index),
                            'host_api': info.get('hostApi', 0)
                        })
                except Exception as e:
                    print(f"[AudioAnalyzer] Error checking device {i}: {e}")
                    continue
            
            # Sort: default first, then by name
            devices.sort(key=lambda d: (not d['default'], d['name']))
            
            if not self.pyaudio:
                temp_audio.terminate()
            
        except Exception as e:
            print(f"[AudioAnalyzer] Error getting devices: {e}")
        
        return devices
    
    def set_device(self, device_index: Optional[int]) -> None:
        """
        Set the audio device to use for capture
        
        Args:
            device_index: Device index or None for auto-detection
        """
        self.selected_device_index = device_index
        print(f"[AudioAnalyzer] Device set to index: {device_index}")
        
        # Restart if already running
        if self.running:
            print("[AudioAnalyzer] Restarting with new device...")
            self.stop()
            time.sleep(0.2)
            self.start()
    
    def start(self) -> bool:
        """
        Start audio capture and analysis using WASAPI loopback
        
        Returns:
            True if started successfully
        """
        if self.running:
            return True
        
        try:
            # Initialize PyAudio (wpatch version with WASAPI support)
            self.pyaudio = pyaudio.PyAudio()
            
            # Determine which device to capture from
            device_index = self.selected_device_index
            
            if device_index is None:
                # No device selected, use default output
                try:
                    default_output = self.pyaudio.get_default_output_device_info()
                    device_index = default_output['index']
                    print(f"[AudioAnalyzer] No device selected, using default: {default_output['name']}")
                except Exception as e:
                    print(f"[AudioAnalyzer] ❌ Could not get default output device: {e}")
                    return False
            
            # Get the output device info
            try:
                output_device_info = self.pyaudio.get_device_info_by_index(device_index)
                print(f"[AudioAnalyzer] Selected output device: {output_device_info['name']}")
                print(f"[AudioAnalyzer] Output channels: {output_device_info['maxOutputChannels']}")
            except Exception as e:
                print(f"[AudioAnalyzer] ❌ Could not get device info for index {device_index}: {e}")
                return False
            
            # Check if this device supports loopback
            # With pyaudiowpatch, we need to get the WASAPI loopback device
            try:
                # Try to get the default WASAPI loopback device
                wasapi_info = self.pyaudio.get_default_wasapi_loopback()
                if wasapi_info:
                    device_index = wasapi_info['index']
                    # Use the device's native sample rate
                    device_sample_rate = int(wasapi_info.get('defaultSampleRate', 48000))
                    print(f"[AudioAnalyzer] ✓ Using WASAPI loopback device: {wasapi_info['name']}")
                    print(f"[AudioAnalyzer] ✓ Loopback channels: {wasapi_info['maxInputChannels']}")
                    print(f"[AudioAnalyzer] ✓ Sample rate: {device_sample_rate} Hz")
                else:
                    print("[AudioAnalyzer] ❌ No WASAPI loopback device available")
                    print("[AudioAnalyzer] This may happen if:")
                    print("[AudioAnalyzer]   1. No audio is currently playing")
                    print("[AudioAnalyzer]   2. Windows audio service is not running")
                    print("[AudioAnalyzer]   3. Audio drivers don't support loopback")
                    return False
            except Exception as e:
                print(f"[AudioAnalyzer] ❌ Error getting WASAPI loopback: {e}")
                return False
            
            # Open audio stream in loopback mode with device's native sample rate
            print(f"[AudioAnalyzer] Opening stream with sample rate: {device_sample_rate} Hz...")
            self.stream = self.pyaudio.open(
                format=pyaudio.paInt16,
                channels=self.CHANNELS,
                rate=device_sample_rate,  # Use device's native rate
                input=True,
                input_device_index=device_index,
                frames_per_buffer=self.CHUNK,
                stream_callback=None  # We'll read manually
            )
            
            # Store the actual sample rate being used
            self._actual_rate = device_sample_rate
            
            self.running = True
            
            # Start analysis thread
            self.analyze_thread = threading.Thread(target=self._analyze_loop, daemon=True)
            self.analyze_thread.start()
            
            print("[AudioAnalyzer] ✓ Started successfully with WASAPI loopback")
            return True
            
        except Exception as e:
            print(f"[AudioAnalyzer] ❌ Failed to start: {e}")
            import traceback
            traceback.print_exc()
            self.stop()
            return False
    
    def stop(self) -> None:
        """Stop audio capture and analysis"""
        self.running = False
        
        if self.analyze_thread:
            self.analyze_thread.join(timeout=1.0)
            self.analyze_thread = None
        
        if self.stream:
            try:
                self.stream.stop_stream()
                self.stream.close()
            except:
                pass
            self.stream = None
        
        if self.pyaudio:
            try:
                self.pyaudio.terminate()
            except:
                pass
            self.pyaudio = None
        
        print("[AudioAnalyzer] Stopped")
    
    def _analyze_loop(self) -> None:
        """Main analysis loop (runs in background thread)"""
        print("[AudioAnalyzer] Analysis loop started")
        sample_count = 0
        
        while self.running:
            try:
                if not self.stream or not self.stream.is_active():
                    time.sleep(0.1)
                    continue
                
                # Read audio data
                data = self.stream.read(self.CHUNK, exception_on_overflow=False)
                
                # Convert to numpy array
                audio_data = np.frombuffer(data, dtype=np.int16)
                
                # Log first few samples to verify we're getting data
                if sample_count < 3:
                    max_val = np.max(np.abs(audio_data))
                    print(f"[AudioAnalyzer] Sample {sample_count}: max audio value = {max_val}")
                    sample_count += 1
                
                # Convert to mono if stereo
                if self.CHANNELS == 2:
                    audio_data = audio_data.reshape(-1, 2).mean(axis=1)
                
                # Analyze audio
                self._analyze_audio(audio_data)
                
                # Notify callback
                if self._data_callback:
                    self._data_callback(self.current_data)
                
                # Minimal sleep for maximum responsiveness
                time.sleep(0.005)  # 5ms = 200 Hz update rate
                
            except Exception as e:
                print(f"[AudioAnalyzer] Error in analysis loop: {e}")
                time.sleep(0.1)
    
    def _analyze_audio(self, audio_data: np.ndarray) -> None:
        """
        Analyze audio data and update current_data
        
        Args:
            audio_data: Audio samples as numpy array
        """
        # Calculate amplitude (RMS)
        rms = np.sqrt(np.mean(audio_data**2))
        amplitude = min(1.0, rms / 2000.0)  # More sensitive normalization
        
        # Apply FFT for frequency analysis
        fft = np.fft.rfft(audio_data)
        fft_magnitude = np.abs(fft)
        fft_freq = np.fft.rfftfreq(len(audio_data), 1.0 / self._actual_rate)
        
        # Analyze frequency bands
        bass = self._get_band_intensity(fft_freq, fft_magnitude, *self.BASS_RANGE)
        mid = self._get_band_intensity(fft_freq, fft_magnitude, *self.MID_RANGE)
        treble = self._get_band_intensity(fft_freq, fft_magnitude, *self.TREBLE_RANGE)
        
        # Enhanced beat detection with history
        self._amplitude_history.append(amplitude)
        if len(self._amplitude_history) > self._max_history_length:
            self._amplitude_history.pop(0)
        
        avg_amplitude = np.mean(self._amplitude_history) if self._amplitude_history else amplitude
        
        beat_detected = False
        current_time = time.time()
        
        # Detect beat if current amplitude significantly exceeds recent average
        if (amplitude > avg_amplitude * self._beat_threshold and 
            amplitude > 0.2 and  # Minimum amplitude threshold
            current_time - self._last_beat_time > self._beat_cooldown):
            beat_detected = True
            self._last_beat_time = current_time
            
            # Track beat for BPM calculation
            self._beat_times.append(current_time)
            if len(self._beat_times) > self._max_beat_history:
                self._beat_times.pop(0)
        
        self._last_amplitude = amplitude * 0.8 + self._last_amplitude * 0.2  # Less smoothing for faster response
        
        # Calculate BPM periodically
        if current_time - self._last_bpm_update > self._bpm_update_interval:
            self._bpm = self._calculate_bpm()
            self._last_bpm_update = current_time
        
        # Store spectrum data (limit to displayable range: 20-8000 Hz)
        display_mask = (fft_freq >= 20) & (fft_freq <= 8000)
        self._spectrum_freqs = fft_freq[display_mask]
        self._spectrum_mags = fft_magnitude[display_mask]
        
        # Use amplitude as output volume for visualization
        # (In real implementation, this would capture from output device)
        self._output_volume = amplitude
        
        # Update current data
        self.current_data = AudioData(
            amplitude=amplitude,
            bass=bass,
            mid=mid,
            treble=treble,
            beat_detected=beat_detected,
            spectrum_freqs=self._spectrum_freqs.copy() if self._spectrum_freqs is not None else None,
            spectrum_mags=self._spectrum_mags.copy() if self._spectrum_mags is not None else None,
            bpm=self._bpm,
            output_volume=self._output_volume
        )
    
    def _get_band_intensity(
        self,
        frequencies: np.ndarray,
        magnitudes: np.ndarray,
        min_freq: float,
        max_freq: float
    ) -> float:
        """
        Get intensity of a frequency band
        
        Args:
            frequencies: Frequency bins
            magnitudes: FFT magnitudes
            min_freq: Minimum frequency (Hz)
            max_freq: Maximum frequency (Hz)
            
        Returns:
            Intensity (0.0 - 1.0)
        """
        # Find indices in frequency range
        mask = (frequencies >= min_freq) & (frequencies <= max_freq)
        
        if not np.any(mask):
            return 0.0
        
        # Get mean magnitude in range
        band_magnitude = np.mean(magnitudes[mask])
        
        # Normalize to 0-1 (more sensitive for better reactivity)
        intensity = min(1.0, band_magnitude / 30000.0)
        
        return intensity
    
    def _calculate_bpm(self) -> Optional[float]:
        """
        Calculate BPM from beat timestamps
        
        Returns:
            Detected BPM or None if insufficient data
        """
        if len(self._beat_times) < 4:
            return None
        
        try:
            # Calculate intervals between consecutive beats
            intervals = []
            for i in range(1, len(self._beat_times)):
                interval = self._beat_times[i] - self._beat_times[i-1]
                # Filter out unrealistic intervals
                if 0.3 < interval < 2.0:  # 30-200 BPM range
                    intervals.append(interval)
            
            if len(intervals) < 3:
                return None
            
            # Use median interval for robustness against outliers
            median_interval = np.median(intervals)
            
            # Convert to BPM
            bpm = 60.0 / median_interval
            
            # Clamp to reasonable range
            bpm = max(60.0, min(200.0, bpm))
            
            # Round to 1 decimal place
            return round(bpm, 1)
            
        except Exception as e:
            print(f"[AudioAnalyzer] Error calculating BPM: {e}")
            return None
    
    def get_current_data(self) -> AudioData:
        """Get current audio analysis data"""
        return self.current_data
    
    def is_running(self) -> bool:
        """Check if analyzer is running"""
        return self.running
