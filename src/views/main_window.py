"""
Main GUI Application Window
Modern UI using CustomTkinter
"""

import customtkinter as ctk
from tkinter import messagebox
from typing import Optional
import sys
import os
import threading
import time
from PIL import Image, ImageDraw

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from src.controllers.app_controller import AppController
from src.utils.config import Config
from src.utils.autostart import WindowsAutoStart
from src.models.rodecaster_midi import ConnectionStatus
from src.models.hue_bridge import HueConnectionStatus
from src.views.hue_discovery_dialog import HueDiscoveryDialog

try:
    import pystray
    TRAY_AVAILABLE = True
except ImportError:
    TRAY_AVAILABLE = False
    print("[MainWindow] pystray not available - system tray disabled")


class MainWindow(ctk.CTk):
    """Main application window"""
    
    def __init__(self):
        super().__init__()
        
        # Initialize configuration and controller
        self.config = Config()
        self.controller = AppController(self.config)
        
        # System tray
        self.tray_icon = None
        self._create_tray_icon()
        
        # Set up window
        self.title("Rodecaster Hue")
        self.geometry("900x800")
        self.resizable(True, True)  # Enable window resizing
        self.minsize(800, 600)  # Set minimum size
        
        # Set theme
        ctk.set_appearance_mode(self.config.get('theme', 'dark'))
        ctk.set_default_color_theme("blue")
        
        # Create UI
        self._create_ui()
        
        # Set up callbacks
        self.controller.set_rodecaster_status_callback(self._on_rodecaster_status)
        self.controller.set_hue_status_callback(self._on_hue_status)
        self.controller.set_slider_values_callback(self._on_slider_values)
        self.controller.set_party_mode_callback(self._on_party_mode_update)
        
        # Handle window close
        self.protocol("WM_DELETE_WINDOW", self._on_closing)
        
        # Auto-connect if configured
        if self.config.hue_bridge_ip:
            self.after(500, self._auto_connect)
    
    def _create_ui(self):
        """Create the user interface"""
        # Configure grid
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)  # Main content should expand
        self.grid_rowconfigure(2, weight=0)  # Status bar fixed
        self.grid_rowconfigure(3, weight=0)  # Watermark fixed
        
        # Title frame
        self._create_title_frame()
        
        # Main content frame (scrollable)
        self._create_main_content()
        
        # Status bar
        self._create_status_bar()
        
        # Watermark
        self._create_watermark()
    
    def _create_title_frame(self):
        """Create title section"""
        title_frame = ctk.CTkFrame(self, fg_color="transparent")
        title_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        
        title_label = ctk.CTkLabel(
            title_frame,
            text="🎚️ Rodecaster Hue",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack()
        
        subtitle_label = ctk.CTkLabel(
            title_frame,
            text="Control Philips Hue lights with Rodecaster Pro",
            font=ctk.CTkFont(size=14),
            text_color="gray"
        )
        subtitle_label.pack()
    
    def _create_main_content(self):
        """Create main content area"""
        # Scrollable main container
        main_scroll = ctk.CTkScrollableFrame(self)
        main_scroll.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        main_scroll.grid_columnconfigure(0, weight=1)
        main_scroll.grid_columnconfigure(1, weight=1)
        
        # Connection panels container
        panels_frame = ctk.CTkFrame(main_scroll, fg_color="transparent")
        panels_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 20))
        panels_frame.grid_columnconfigure(0, weight=1)
        panels_frame.grid_columnconfigure(1, weight=1)
        
        # Connection panels
        self._create_rodecaster_panel(panels_frame)
        self._create_hue_panel(panels_frame)
        
        # Control panel (Start/Stop)
        self._create_control_panel(main_scroll)
        
        # Slider values display
        self._create_sliders_panel(main_scroll)
        
        # Party mode visualization panel
        self._create_party_mode_panel(main_scroll)
        
        # Settings panel
        self._create_settings_panel(main_scroll)
    
    def _create_rodecaster_panel(self, parent):
        """Create Rodecaster connection panel"""
        frame = ctk.CTkFrame(parent)
        frame.grid(row=0, column=0, padx=(0, 10), pady=(0, 20), sticky="nsew")
        
        # Title
        title = ctk.CTkLabel(
            frame,
            text="🎚️ Rodecaster Pro",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        title.pack(padx=20, pady=(15, 10))
        
        # Status indicator
        self.rodecaster_status_label = ctk.CTkLabel(
            frame,
            text="● Disconnected",
            font=ctk.CTkFont(size=14),
            text_color="gray"
        )
        self.rodecaster_status_label.pack(padx=20, pady=5)
        
        # Status message
        self.rodecaster_message_label = ctk.CTkLabel(
            frame,
            text="Click Connect to search for device",
            font=ctk.CTkFont(size=12),
            text_color="gray",
            wraplength=250
        )
        self.rodecaster_message_label.pack(padx=20, pady=5)
        
        # Connect button
        self.rodecaster_connect_btn = ctk.CTkButton(
            frame,
            text="Connect",
            command=self._connect_rodecaster,
            width=200
        )
        self.rodecaster_connect_btn.pack(padx=20, pady=(10, 5))
        
        # Calibrate button
        self.rodecaster_calibrate_btn = ctk.CTkButton(
            frame,
            text="Start Calibration",
            command=self._toggle_calibration,
            width=200,
            fg_color="gray40",
            hover_color="gray30",
            state="disabled"
        )
        self.rodecaster_calibrate_btn.pack(padx=20, pady=(5, 10))
        
        # Calibration status label
        self.calibration_status_label = ctk.CTkLabel(
            frame,
            text="",
            font=ctk.CTkFont(size=11),
            text_color="gray",
            wraplength=250
        )
        self.calibration_status_label.pack(padx=20, pady=(0, 20))
        
        self._calibrating = False
    
    def _create_hue_panel(self, parent):
        """Create Hue Bridge connection panel"""
        frame = ctk.CTkFrame(parent)
        frame.grid(row=0, column=1, padx=(10, 0), pady=(0, 20), sticky="nsew")
        
        # Title
        title = ctk.CTkLabel(
            frame,
            text="💡 Philips Hue",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        title.pack(padx=20, pady=(15, 10))
        
        # Status indicator
        self.hue_status_label = ctk.CTkLabel(
            frame,
            text="● Disconnected",
            font=ctk.CTkFont(size=14),
            text_color="gray"
        )
        self.hue_status_label.pack(padx=20, pady=5)
        
        # Bridge info label (shows IP when connected)
        self.hue_bridge_info_label = ctk.CTkLabel(
            frame,
            text="",
            font=ctk.CTkFont(size=11),
            text_color="gray",
            wraplength=250
        )
        self.hue_bridge_info_label.pack(padx=20, pady=2)
        
        # Status message
        self.hue_message_label = ctk.CTkLabel(
            frame,
            text="Click 'Discover' to find your Hue Bridge",
            font=ctk.CTkFont(size=12),
            text_color="gray",
            wraplength=250
        )
        self.hue_message_label.pack(padx=20, pady=5)
        
        # Discover button
        self.hue_discover_btn = ctk.CTkButton(
            frame,
            text="🔍 Discover Bridge",
            command=self._discover_hue,
            width=200,
            fg_color="#2b825b",
            hover_color="#1f5d42"
        )
        self.hue_discover_btn.pack(padx=20, pady=(10, 5))
        
        # Connect button (for reconnecting)
        self.hue_connect_btn = ctk.CTkButton(
            frame,
            text="Reconnect",
            command=self._connect_hue,
            width=200,
            state="disabled"
        )
        self.hue_connect_btn.pack(padx=20, pady=(5, 20))
    
    def _create_control_panel(self, parent):
        """Create control panel with start/stop button"""
        frame = ctk.CTkFrame(parent)
        frame.grid(row=1, column=0, columnspan=2, pady=(0, 20), sticky="ew", padx=0)
        
        # Container
        control_container = ctk.CTkFrame(frame, fg_color="transparent")
        control_container.pack(fill="x", padx=20, pady=15)
        
        # Status indicator
        self.control_status_label = ctk.CTkLabel(
            control_container,
            text="● Control Inactive",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="gray"
        )
        self.control_status_label.pack(pady=(0, 10))
        
        # Start/Stop button
        self.control_button = ctk.CTkButton(
            control_container,
            text="▶ Start Control",
            command=self._toggle_control,
            width=250,
            height=50,
            font=ctk.CTkFont(size=16, weight="bold"),
            fg_color="#16a34a",
            hover_color="#15803d"
        )
        self.control_button.pack(pady=(0, 5))
        
        # Info label
        self.control_info_label = ctk.CTkLabel(
            control_container,
            text="Connect Rodecaster and Hue, then calibrate to start",
            font=ctk.CTkFont(size=11),
            text_color="gray"
        )
        self.control_info_label.pack()
        
        self._control_active = False
    
    def _create_sliders_panel(self, parent):
        """Create slider values display panel"""
        frame = ctk.CTkFrame(parent)
        frame.grid(row=2, column=0, columnspan=2, pady=(0, 20), sticky="nsew", padx=0)
        
        # Title
        title = ctk.CTkLabel(
            frame,
            text="Slider Values",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        title.pack(padx=20, pady=(15, 10))
        
        # Sliders container
        sliders_container = ctk.CTkFrame(frame, fg_color="transparent")
        sliders_container.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        
        # Line 2 - Brightness
        self._create_slider_display(
            sliders_container,
            "Line 2 - Brightness",
            "slider_2",
            0
        )
        
        # Line 3 - Color (Hue)
        self._create_slider_display(
            sliders_container,
            "Line 3 - Color (Hue)",
            "slider_3",
            1
        )
        
        # Line 4 - Party Mode
        self._create_slider_display(
            sliders_container,
            "Line 4 - Party Mode 🎉",
            "slider_4",
            2
        )
    
    def _create_slider_display(self, parent, label_text, slider_name, row):
        """Create a slider value display row"""
        container = ctk.CTkFrame(parent)
        container.pack(fill="x", pady=5)
        
        # Label
        label = ctk.CTkLabel(
            container,
            text=label_text,
            font=ctk.CTkFont(size=14),
            width=200,
            anchor="w"
        )
        label.pack(side="left", padx=(10, 20))
        
        # Progress bar
        progress = ctk.CTkProgressBar(container, width=300)
        progress.pack(side="left", padx=10)
        progress.set(0)
        
        # Value label
        value_label = ctk.CTkLabel(
            container,
            text="Not calibrated",
            font=ctk.CTkFont(size=14, family="Courier New"),
            width=120
        )
        value_label.pack(side="left", padx=10)
        
        # Store references
        setattr(self, f"{slider_name}_progress", progress)
        setattr(self, f"{slider_name}_label", value_label)
    
    def _create_party_mode_panel(self, parent):
        """Create party mode visualization panel"""
        self.party_mode_frame = ctk.CTkFrame(parent)
        self.party_mode_frame.grid(row=3, column=0, columnspan=2, pady=(0, 20), sticky="nsew", padx=0)
        
        # Title
        title = ctk.CTkLabel(
            self.party_mode_frame,
            text="🎉 Party Mode - Live Preview",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        title.pack(padx=20, pady=(15, 10))
        
        # Audio visualization container
        audio_viz_container = ctk.CTkFrame(self.party_mode_frame, fg_color="transparent")
        audio_viz_container.pack(fill="x", padx=20, pady=(0, 10))
        
        # Beat indicator
        beat_frame = ctk.CTkFrame(audio_viz_container)
        beat_frame.pack(fill="x", pady=5)
        
        beat_label = ctk.CTkLabel(
            beat_frame,
            text="Beat:",
            font=ctk.CTkFont(size=14, weight="bold"),
            width=80,
            anchor="w"
        )
        beat_label.pack(side="left", padx=(10, 10))
        
        self.beat_indicator = ctk.CTkLabel(
            beat_frame,
            text="●",
            font=ctk.CTkFont(size=24),
            text_color="gray",
            width=40
        )
        self.beat_indicator.pack(side="left", padx=5)
        
        # BPM display
        self.bpm_label = ctk.CTkLabel(
            beat_frame,
            text="BPM: --",
            font=ctk.CTkFont(size=14, weight="bold"),
            width=100
        )
        self.bpm_label.pack(side="left", padx=20)
        
        # Amplitude bar
        amp_frame = ctk.CTkFrame(audio_viz_container)
        amp_frame.pack(fill="x", pady=5)
        
        amp_label = ctk.CTkLabel(
            amp_frame,
            text="Volume:",
            font=ctk.CTkFont(size=14),
            width=80,
            anchor="w"
        )
        amp_label.pack(side="left", padx=(10, 10))
        
        self.amplitude_bar = ctk.CTkProgressBar(amp_frame, width=400)
        self.amplitude_bar.pack(side="left", padx=10)
        self.amplitude_bar.set(0)
        
        self.amplitude_label = ctk.CTkLabel(
            amp_frame,
            text="0%",
            font=ctk.CTkFont(size=14),
            width=50
        )
        self.amplitude_label.pack(side="left", padx=5)
        
        # Bass bar
        bass_frame = ctk.CTkFrame(audio_viz_container)
        bass_frame.pack(fill="x", pady=5)
        
        bass_label = ctk.CTkLabel(
            bass_frame,
            text="🔴 Bass:",
            font=ctk.CTkFont(size=14),
            width=80,
            anchor="w"
        )
        bass_label.pack(side="left", padx=(10, 10))
        
        self.bass_bar = ctk.CTkProgressBar(bass_frame, width=400, progress_color="#ef4444")
        self.bass_bar.pack(side="left", padx=10)
        self.bass_bar.set(0)
        
        self.bass_label = ctk.CTkLabel(
            bass_frame,
            text="0%",
            font=ctk.CTkFont(size=14),
            width=50
        )
        self.bass_label.pack(side="left", padx=5)
        
        # Mid bar
        mid_frame = ctk.CTkFrame(audio_viz_container)
        mid_frame.pack(fill="x", pady=5)
        
        mid_label = ctk.CTkLabel(
            mid_frame,
            text="🟢 Mid:",
            font=ctk.CTkFont(size=14),
            width=80,
            anchor="w"
        )
        mid_label.pack(side="left", padx=(10, 10))
        
        self.mid_bar = ctk.CTkProgressBar(mid_frame, width=400, progress_color="#22c55e")
        self.mid_bar.pack(side="left", padx=10)
        self.mid_bar.set(0)
        
        self.mid_label = ctk.CTkLabel(
            mid_frame,
            text="0%",
            font=ctk.CTkFont(size=14),
            width=50
        )
        self.mid_label.pack(side="left", padx=5)
        
        # Treble bar
        treble_frame = ctk.CTkFrame(audio_viz_container)
        treble_frame.pack(fill="x", pady=5)
        
        treble_label = ctk.CTkLabel(
            treble_frame,
            text="🔵 Treble:",
            font=ctk.CTkFont(size=14),
            width=80,
            anchor="w"
        )
        treble_label.pack(side="left", padx=(10, 10))
        
        self.treble_bar = ctk.CTkProgressBar(treble_frame, width=400, progress_color="#3b82f6")
        self.treble_bar.pack(side="left", padx=10)
        self.treble_bar.set(0)
        
        self.treble_label = ctk.CTkLabel(
            treble_frame,
            text="0%",
            font=ctk.CTkFont(size=14),
            width=50
        )
        self.treble_label.pack(side="left", padx=5)
        
        # Spectrum analyzer section
        spectrum_container = ctk.CTkFrame(self.party_mode_frame)
        spectrum_container.pack(fill="x", padx=20, pady=(10, 10))
        
        spectrum_title = ctk.CTkLabel(
            spectrum_container,
            text="📊 Frequency Spectrum (20 Hz - 8000 Hz)",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        spectrum_title.pack(padx=10, pady=(10, 5))
        
        # Canvas for spectrum visualization
        try:
            from tkinter import Canvas
            self.spectrum_canvas = Canvas(
                spectrum_container,
                width=700,
                height=150,
                bg="#1f1f1f",
                highlightthickness=0
            )
            self.spectrum_canvas.pack(padx=10, pady=(5, 10))
        except:
            # Fallback if Canvas not available
            self.spectrum_canvas = None
            fallback_label = ctk.CTkLabel(
                spectrum_container,
                text="Spectrum display not available",
                text_color="gray"
            )
            fallback_label.pack(padx=10, pady=10)
        
        # Output volume graph section
        output_container = ctk.CTkFrame(self.party_mode_frame)
        output_container.pack(fill="x", padx=20, pady=(10, 10))
        
        output_title = ctk.CTkLabel(
            output_container,
            text="🔊 Output Device Volume",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        output_title.pack(padx=10, pady=(10, 5))
        
        # Canvas for output volume waveform
        try:
            from tkinter import Canvas
            self.output_canvas = Canvas(
                output_container,
                width=700,
                height=80,
                bg="#1f1f1f",
                highlightthickness=0
            )
            self.output_canvas.pack(padx=10, pady=(5, 10))
            
            # Initialize volume history
            self._output_volume_history = [0.0] * 200  # 200 data points
        except:
            self.output_canvas = None
        
        # Color preview section
        color_preview_container = ctk.CTkFrame(self.party_mode_frame)
        color_preview_container.pack(fill="x", padx=20, pady=(10, 10))
        
        color_title = ctk.CTkLabel(
            color_preview_container,
            text="Current Colors:",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        color_title.pack(padx=10, pady=(10, 5))
        
        # Color blocks container
        self.color_blocks_container = ctk.CTkFrame(color_preview_container, fg_color="transparent")
        self.color_blocks_container.pack(fill="x", padx=10, pady=(5, 10))
        
        # Create 6 color preview blocks
        self.color_blocks = []
        for i in range(6):
            block = ctk.CTkLabel(
                self.color_blocks_container,
                text="",
                width=100,
                height=60,
                corner_radius=8,
                fg_color="gray20"
            )
            block.pack(side="left", padx=5, pady=5)
            self.color_blocks.append(block)
        
        # Audio device selection section
        device_container = ctk.CTkFrame(self.party_mode_frame)
        device_container.pack(fill="x", padx=20, pady=(10, 20))
        
        device_title = ctk.CTkLabel(
            device_container,
            text="🎤 Audio Input Device:",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        device_title.pack(padx=10, pady=(10, 5))
        
        # Device selection dropdown
        device_select_frame = ctk.CTkFrame(device_container, fg_color="transparent")
        device_select_frame.pack(fill="x", padx=10, pady=(5, 10))
        
        self.audio_device_combo = ctk.CTkComboBox(
            device_select_frame,
            width=500,
            command=self._on_audio_device_change
        )
        self.audio_device_combo.pack(side="left", padx=(10, 10))
        
        refresh_device_btn = ctk.CTkButton(
            device_select_frame,
            text="🔄 Refresh",
            width=100,
            command=self._refresh_audio_devices
        )
        refresh_device_btn.pack(side="left", padx=5)
        
        # Load audio devices
        self._refresh_audio_devices()
    
    def _create_settings_panel(self, parent):
        """Create settings panel"""
        frame = ctk.CTkFrame(parent)
        frame.grid(row=4, column=0, columnspan=2, sticky="ew", padx=0, pady=(0, 20))
        
        # Title
        title = ctk.CTkLabel(
            frame,
            text="⚙️ Settings",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        title.pack(padx=20, pady=(15, 10))
        
        # Settings container
        settings_container = ctk.CTkFrame(frame, fg_color="transparent")
        settings_container.pack(fill="x", padx=20, pady=(0, 20))
        
        # Entertainment area info
        area_frame = ctk.CTkFrame(settings_container, fg_color="transparent")
        area_frame.pack(fill="x", pady=5)
        
        area_label = ctk.CTkLabel(
            area_frame,
            text="Entertainment Area:",
            width=150,
            anchor="w"
        )
        area_label.pack(side="left", padx=(0, 10))
        
        self.entertainment_area_label = ctk.CTkLabel(
            area_frame,
            text="None configured",
            width=200,
            anchor="w",
            text_color="gray"
        )
        self.entertainment_area_label.pack(side="left", padx=5)
        
        reconfigure_btn = ctk.CTkButton(
            area_frame,
            text="Reconfigure",
            command=self._discover_hue,
            width=100
        )
        reconfigure_btn.pack(side="left", padx=5)
        
        # Auto-start checkbox
        autostart_frame = ctk.CTkFrame(settings_container, fg_color="transparent")
        autostart_frame.pack(fill="x", pady=10)
        
        self.autostart_checkbox = ctk.CTkCheckBox(
            autostart_frame,
            text="Start automatically when Windows boots",
            command=self._toggle_autostart
        )
        self.autostart_checkbox.pack(side="left")
        
        # Set initial state
        if WindowsAutoStart.is_enabled():
            self.autostart_checkbox.select()
    
    def _toggle_autostart(self):
        """Toggle Windows auto-start"""
        if self.autostart_checkbox.get():
            # Enable auto-start
            success = WindowsAutoStart.enable()
            if not success:
                messagebox.showerror("Error", "Failed to enable auto-start")
                self.autostart_checkbox.deselect()
        else:
            # Disable auto-start
            success = WindowsAutoStart.disable()
            if not success:
                messagebox.showerror("Error", "Failed to disable auto-start")
                self.autostart_checkbox.select()
    
    def _create_status_bar(self):
        """Create status bar"""
        status_frame = ctk.CTkFrame(self, height=40)
        status_frame.grid(row=2, column=0, padx=20, pady=(0, 10), sticky="ew")
        
        self.status_label = ctk.CTkLabel(
            status_frame,
            text="Ready",
            font=ctk.CTkFont(size=12),
            anchor="w"
        )
        self.status_label.pack(side="left", padx=20, pady=10)
    
    def _create_watermark(self):
        """Create watermark footer"""
        watermark_frame = ctk.CTkFrame(self, fg_color="transparent")
        watermark_frame.grid(row=3, column=0, padx=20, pady=(0, 15), sticky="ew")
        
        watermark_label = ctk.CTkLabel(
            watermark_frame,
            text="Made with ❤️ by Lucas van Borkulo",
            font=ctk.CTkFont(size=11),
            text_color="gray"
        )
        watermark_label.pack()
    
    # Event handlers
    
    def _connect_rodecaster(self):
        """Connect to Rodecaster Pro"""
        self.rodecaster_connect_btn.configure(state="disabled", text="Connecting...")
        self.update()
        
        success = self.controller.connect_rodecaster()
        
        if success:
            # Start polling
            self.controller.start_polling()
            # Try to auto-start control if all prerequisites met
            self._auto_start_control()
        else:
            self.rodecaster_connect_btn.configure(state="normal", text="Retry")
    
    def _toggle_calibration(self):
        """Start or stop calibration"""
        if not self._calibrating:
            # Start calibration
            success = self.controller.start_calibration()
            if success:
                self._calibrating = True
                self.rodecaster_calibrate_btn.configure(
                    text="Stop Calibration",
                    fg_color="#dc2626",
                    hover_color="#b91c1c"
                )
                self.calibration_status_label.configure(
                    text="Move sliders one at a time:\n1st moved = Brightness (Line 2)\n2nd moved = Color (Line 3)\n3rd moved = Line 4\n\nMove each 30+ points to detect"
                )
                # Start update timer
                self._update_calibration_status()
            else:
                messagebox.showerror("Error", "Failed to start calibration")
        else:
            # Stop calibration
            success = self.controller.stop_calibration()
            self._calibrating = False
            self.rodecaster_calibrate_btn.configure(
                text="Start Calibration",
                fg_color="#2563eb",
                hover_color="#1e40af"
            )
            
            if success:
                messagebox.showinfo("Success", "Calibration complete!")
                self.calibration_status_label.configure(text="Calibration successful ✓")
                # Try to auto-start control if all prerequisites met
                self._auto_start_control()
            else:
                messagebox.showwarning("Warning", "Calibration incomplete - not all sliders detected")
                self.calibration_status_label.configure(text="Calibration incomplete")
    
    def _update_calibration_status(self):
        """Update calibration status display"""
        if not self._calibrating:
            return
        
        status = self.controller.get_calibration_status()
        if status:
            # Build status message
            slider_statuses = []
            for slider in status['sliders']:
                if slider['moved']:
                    slider_statuses.append(f"{slider['name']}: ✓ Detected (CH{slider['channel']} CC#{slider['cc_num']})")
                elif slider['current'] is not None:
                    slider_statuses.append(f"{slider['name']}: ⚡ Moving ({slider['range']}/30)")
                else:
                    slider_statuses.append(f"{slider['name']}: ⏳ Waiting for movement...")
            
            status_text = "\n".join(slider_statuses)
            self.calibration_status_label.configure(text=status_text)
        
        # Schedule next update (100ms for responsive feedback)
        if self._calibrating:
            self.after(100, self._update_calibration_status)
    
    def _discover_hue(self):
        """Open Hue bridge discovery dialog"""
        HueDiscoveryDialog(self, self._on_hue_configured)
    
    def _on_hue_configured(self, bridge_ip: str, username: str, entertainment_area_id: str):
        """Handle Hue configuration from discovery dialog"""
        # Save configuration
        self.config.hue_bridge_ip = bridge_ip
        self.config.set('hue_username', username)
        self.config.set('entertainment_area_id', entertainment_area_id)
        self.config.save()
        
        # Connect to the bridge
        self.hue_connect_btn.configure(state="disabled", text="Connecting...")
        self.hue_discover_btn.configure(state="disabled")
        self.update()
        
        success = self.controller.connect_hue(bridge_ip)
        
        if success:
            # Set entertainment area
            self.controller.set_entertainment_area(entertainment_area_id)
            self._update_entertainment_area_display()
            self.hue_connect_btn.configure(state="normal", text="Reconnect")
            self.hue_bridge_info_label.configure(
                text=f"Bridge: {bridge_ip}",
                text_color="lightblue"
            )
            messagebox.showinfo(
                "Success",
                f"Connected to Hue Bridge!\nEntertainment area configured."
            )
            # Try to auto-start control if all prerequisites met
            self._auto_start_control()
        else:
            self.hue_connect_btn.configure(state="normal", text="Retry")
        
        self.hue_discover_btn.configure(state="normal")
    
    def _connect_hue(self):
        """Connect to Hue Bridge using stored configuration"""
        bridge_ip = self.config.hue_bridge_ip
        
        # If no config, prompt to use discovery
        if not bridge_ip:
            response = messagebox.askyesno(
                "No Configuration",
                "No Hue Bridge configured. Would you like to discover one now?"
            )
            if response:
                self._discover_hue()
            return
        
        self.hue_connect_btn.configure(state="disabled", text="Connecting...")
        self.update()
        
        success = self.controller.connect_hue(bridge_ip)
        
        if success:
            self._update_entertainment_area_display()
            self.hue_connect_btn.configure(state="normal", text="Reconnect")
            # Try to auto-start control if all prerequisites met
            self._auto_start_control()
        else:
            self.hue_connect_btn.configure(state="normal", text="Retry")
    
    def _toggle_control(self):
        """Toggle control on/off"""
        if not self._control_active:
            # Check prerequisites
            if not self.controller.rodecaster.is_connected():
                messagebox.showwarning("Not Ready", "Please connect Rodecaster Pro first")
                return
            
            if not self.controller.hue.is_connected():
                messagebox.showwarning("Not Ready", "Please connect to Hue Bridge first")
                return
            
            # Check if calibration is done
            calibration = self.controller.rodecaster.get_calibration()
            if not calibration or 'line_2' not in calibration:
                messagebox.showwarning("Not Ready", "Please calibrate sliders first")
                return
            
            # Start control
            self._control_active = True
            self.controller.enable_control()
            self.control_button.configure(
                text="⏸ Stop Control",
                fg_color="#dc2626",
                hover_color="#b91c1c"
            )
            self.control_status_label.configure(
                text="● Control Active",
                text_color="green"
            )
            self.control_info_label.configure(
                text="Lights are now controlled by your sliders"
            )
            self._update_status("Control started - move sliders to control lights")
        else:
            # Stop control
            self._control_active = False
            self.controller.disable_control()
            self.control_button.configure(
                text="▶ Start Control",
                fg_color="#16a34a",
                hover_color="#15803d"
            )
            self.control_status_label.configure(
                text="● Control Inactive",
                text_color="gray"
            )
            self.control_info_label.configure(
                text="Click Start Control to enable light control"
            )
            self._update_status("Control stopped")
    
    def _auto_start_control(self):
        """Auto-start control if all prerequisites are met"""
        if (self.controller.rodecaster.is_connected() and 
            self.controller.hue.is_connected() and
            not self._control_active):
            
            # Check calibration
            calibration = self.controller.rodecaster.get_calibration()
            if calibration and 'line_2' in calibration:
                print("[AUTO-START] All criteria met, starting control")
                self._toggle_control()
    
    def _save_bridge_ip(self):
        """Save bridge IP to config"""
        ip = self.bridge_ip_entry.get().strip()
        self.config.hue_bridge_ip = ip
        self.config.save()
        self._update_status("Bridge IP saved")
    
    def _update_entertainment_area_display(self):
        """Update entertainment area display"""
        area_info = self.controller.get_entertainment_area_info()
        if area_info['area_id']:
            area_id = area_info['area_id']
            light_count = area_info['light_count']
            self.entertainment_area_label.configure(
                text=f"Area #{area_id} ({light_count} lights)",
                text_color="lightblue"
            )
        else:
            self.entertainment_area_label.configure(
                text="None configured",
                text_color="gray"
            )
    
    def _auto_connect(self):
        """Auto-connect on startup with retry logic"""
        # Try Rodecaster with retries
        threading.Thread(target=self._auto_connect_rodecaster, daemon=True).start()
        
        # Try Hue if IP is configured
        if self.config.hue_bridge_ip:
            success = self.controller.connect_hue()
            if success:
                self._update_entertainment_area_display()
    
    def _auto_connect_rodecaster(self):
        """Auto-connect to Rodecaster in background thread"""
        max_retries = 5
        for i in range(max_retries):
            success = self.controller.connect_rodecaster()
            if success:
                break
            if i < max_retries - 1:
                time.sleep(1)  # Wait 1 second between retries
    
    # Callbacks from controller
    
    def _on_rodecaster_status(self, status: ConnectionStatus, message: str):
        """Handle Rodecaster status change"""
        status_colors = {
            ConnectionStatus.DISCONNECTED: "gray",
            ConnectionStatus.CONNECTING: "orange",
            ConnectionStatus.CONNECTED: "green",
            ConnectionStatus.CALIBRATING: "yellow",
            ConnectionStatus.ERROR: "red"
        }
        
        status_text = {
            ConnectionStatus.DISCONNECTED: "● Disconnected",
            ConnectionStatus.CONNECTING: "● Connecting...",
            ConnectionStatus.CONNECTED: "● Connected",
            ConnectionStatus.CALIBRATING: "● Calibrating...",
            ConnectionStatus.ERROR: "● Error"
        }
        
        self.rodecaster_status_label.configure(
            text=status_text.get(status, "● Unknown"),
            text_color=status_colors.get(status, "gray")
        )
        self.rodecaster_message_label.configure(text=message)
        
        if status == ConnectionStatus.CONNECTED:
            self.rodecaster_connect_btn.configure(
                state="normal",
                text="Disconnect",
                command=self._disconnect_rodecaster
            )
            if not self._calibrating:
                self.rodecaster_calibrate_btn.configure(state="normal")
        elif status == ConnectionStatus.CALIBRATING:
            self.rodecaster_connect_btn.configure(state="disabled")
            # Keep calibrate button enabled so user can stop
            self.rodecaster_calibrate_btn.configure(state="normal")
        else:
            self.rodecaster_connect_btn.configure(
                state="normal",
                text="Connect",
                command=self._connect_rodecaster
            )
            self.rodecaster_calibrate_btn.configure(state="disabled")
    
    def _on_hue_status(self, status: HueConnectionStatus, message: str):
        """Handle Hue status change"""
        status_colors = {
            HueConnectionStatus.DISCONNECTED: "gray",
            HueConnectionStatus.CONNECTING: "orange",
            HueConnectionStatus.CONNECTED: "green",
            HueConnectionStatus.NEEDS_BUTTON_PRESS: "yellow",
            HueConnectionStatus.ERROR: "red"
        }
        
        status_text = {
            HueConnectionStatus.DISCONNECTED: "● Disconnected",
            HueConnectionStatus.CONNECTING: "● Connecting...",
            HueConnectionStatus.CONNECTED: "● Connected",
            HueConnectionStatus.NEEDS_BUTTON_PRESS: "● Press Button",
            HueConnectionStatus.ERROR: "● Error"
        }
        
        self.hue_status_label.configure(
            text=status_text.get(status, "● Unknown"),
            text_color=status_colors.get(status, "gray")
        )
        self.hue_message_label.configure(text=message)
        
        if status == HueConnectionStatus.CONNECTED:
            # Show bridge IP when connected
            if self.config.hue_bridge_ip:
                self.hue_bridge_info_label.configure(
                    text=f"Bridge: {self.config.hue_bridge_ip}",
                    text_color="lightblue"
                )
            
            self.hue_connect_btn.configure(
                state="normal",
                text="Disconnect",
                command=self._disconnect_hue
            )
        elif status == HueConnectionStatus.DISCONNECTED:
            # Clear bridge info when disconnected
            self.hue_bridge_info_label.configure(text="")
        else:
            self.hue_connect_btn.configure(
                state="normal",
                text="Connect",
                command=self._connect_hue
            )
    
    def _on_slider_values(self, slider_2: int, slider_3: int, slider_4: int):
        """Handle slider value changes"""
        # Update slider 2 (brightness)
        self.slider_2_progress.set(slider_2 / 255.0)
        self.slider_2_label.configure(text=f"{slider_2:3d} / 255")
        
        # Update slider 3 (hue)
        self.slider_3_progress.set(slider_3 / 255.0)
        self.slider_3_label.configure(text=f"{slider_3:3d} / 255")
        
        # Update slider 4
        self.slider_4_progress.set(slider_4 / 255.0)
        self.slider_4_label.configure(text=f"{slider_4:3d} / 255")
        
        # Force UI update
        self.update_idletasks()
    
    def _on_party_mode_update(self, intensity: float, audio_data):
        """Handle party mode audio data updates"""
        if audio_data is None:
            # Party mode disabled - reset visualization
            self.amplitude_bar.set(0)
            self.amplitude_label.configure(text="0%")
            self.bass_bar.set(0)
            self.bass_label.configure(text="0%")
            self.mid_bar.set(0)
            self.mid_label.configure(text="0%")
            self.treble_bar.set(0)
            self.treble_label.configure(text="0%")
            self.beat_indicator.configure(text_color="gray")
            self.bpm_label.configure(text="BPM: --")
            
            # Reset color blocks
            for block in self.color_blocks:
                block.configure(fg_color="gray20")
            return
        
        # Update audio visualization
        amplitude = audio_data.get('amplitude', 0.0)
        bass = audio_data.get('bass', 0.0)
        mid = audio_data.get('mid', 0.0)
        treble = audio_data.get('treble', 0.0)
        beat_detected = audio_data.get('beat_detected', False)
        bpm = audio_data.get('bpm')
        output_volume = audio_data.get('output_volume', 0.0)
        
        # Update amplitude
        self.amplitude_bar.set(amplitude)
        self.amplitude_label.configure(text=f"{int(amplitude * 100)}%")
        
        # Update frequency bands
        self.bass_bar.set(bass)
        self.bass_label.configure(text=f"{int(bass * 100)}%")
        
        self.mid_bar.set(mid)
        self.mid_label.configure(text=f"{int(mid * 100)}%")
        
        self.treble_bar.set(treble)
        self.treble_label.configure(text=f"{int(treble * 100)}%")
        
        # Update beat indicator - FIX: properly show red on beat
        if beat_detected:
            self.beat_indicator.configure(text_color="#ef4444")  # Red flash
            # Schedule to return to gray after short time
            self.after(100, lambda: self.beat_indicator.configure(text_color="gray"))
        
        # Update BPM display
        if bpm is not None and bpm > 0:
            self.bpm_label.configure(text=f"BPM: {bpm:.0f}")
        else:
            self.bpm_label.configure(text="BPM: --")
        if beat_detected:
            self.beat_indicator.configure(text_color="#ef4444")  # Red flash
            # Schedule return to gray after 100ms
            self.after(100, lambda: self.beat_indicator.configure(text_color="gray"))
        
        # Update output volume graph
        output_volume = audio_data.get('output_volume', 0.0)
        if output_volume is not None:
            self._update_output_volume_graph(output_volume)
        
        # Update color preview blocks
        self._update_color_preview(bass, mid, treble, amplitude, intensity)
        
        # Update spectrum analyzer
        spectrum_freqs = audio_data.get('spectrum_freqs')
        spectrum_mags = audio_data.get('spectrum_mags')
        if spectrum_freqs is not None and spectrum_mags is not None:
            self._update_spectrum(spectrum_freqs, spectrum_mags)
        
        # Force UI update
        self.update_idletasks()
    
    def _update_color_preview(self, bass: float, mid: float, treble: float, amplitude: float, intensity: float):
        """Update color preview blocks based on audio data"""
        import colorsys
        
        # Calculate colors for different light types (simulating the actual effect)
        num_blocks = len(self.color_blocks)
        
        # Base brightness from amplitude
        base_brightness = 0.3 + (amplitude * 0.7)  # 0.3-1.0
        
        for i in range(num_blocks):
            if num_blocks <= 2:
                # Few blocks: alternate bass and treble
                if i % 2 == 0:
                    hue = (bass * 0.12) % 0.23  # Reds/oranges
                    freq_intensity = bass
                else:
                    hue = 0.61 + (treble * 0.30)  # Blues/purples
                    freq_intensity = treble
            else:
                # Multiple blocks: distribute spectrum
                if i % 3 == 0:
                    hue = (bass * 0.12) % 0.18  # Reds/oranges
                    freq_intensity = bass
                elif i % 3 == 1:
                    hue = 0.27 + (mid * 0.30)  # Greens/cyans
                    freq_intensity = mid
                else:
                    hue = 0.61 + (treble * 0.30)  # Blues/purples
                    freq_intensity = treble
            
            # Brightness pumps with frequency
            brightness = base_brightness * (0.5 + freq_intensity * 0.5)
            brightness *= (0.6 + intensity * 0.4)  # Scale by intensity
            brightness = max(0.2, min(1.0, brightness))
            
            # Convert HSV to RGB
            r, g, b = colorsys.hsv_to_rgb(hue, 1.0, brightness)
            color_hex = f"#{int(r*255):02x}{int(g*255):02x}{int(b*255):02x}"
            
            # Update block color
            self.color_blocks[i].configure(fg_color=color_hex)
    
    def _update_spectrum(self, freqs, mags):
        """Update spectrum analyzer visualization"""
        if not self.spectrum_canvas:
            return
        
        try:
            import numpy as np
            
            # Clear canvas
            self.spectrum_canvas.delete("all")
            
            canvas_width = 700
            canvas_height = 150
            
            if len(freqs) == 0 or len(mags) == 0:
                return
            
            # Downsample for display (too many bars is too dense)
            num_bars = 100
            if len(freqs) > num_bars:
                indices = np.linspace(0, len(freqs) - 1, num_bars, dtype=int)
                freqs = freqs[indices]
                mags = mags[indices]
            
            bar_width = canvas_width / len(mags)
            
            # Normalize magnitudes for display (log scale for better visualization)
            max_mag = np.max(mags) if np.max(mags) > 0 else 1
            normalized_mags = np.log1p(mags) / np.log1p(max_mag)  # Log scale
            
            # Draw bars
            for i, (freq, mag) in enumerate(zip(freqs, normalized_mags)):
                x1 = i * bar_width
                x2 = x1 + bar_width - 1
                
                # Bar height
                bar_height = mag * canvas_height * 0.9
                y1 = canvas_height - bar_height
                y2 = canvas_height
                
                # Color based on frequency range
                if freq < 250:  # Bass - Red
                    color = "#ef4444"
                elif freq < 2000:  # Mid - Green
                    color = "#22c55e"
                else:  # Treble - Blue
                    color = "#3b82f6"
                
                # Draw bar
                self.spectrum_canvas.create_rectangle(
                    x1, y1, x2, y2,
                    fill=color,
                    outline=""
                )
            
            # Draw frequency labels
            self.spectrum_canvas.create_text(
                10, 10,
                text="20 Hz",
                fill="gray",
                anchor="nw",
                font=("Arial", 8)
            )
            self.spectrum_canvas.create_text(
                canvas_width - 10, 10,
                text="8 kHz",
                fill="gray",
                anchor="ne",
                font=("Arial", 8)
            )
            
        except Exception as e:
            print(f"[MainWindow] Error updating spectrum: {e}")
    
    def _update_output_volume_graph(self, volume: float):
        """Update the output volume waveform graph"""
        try:
            # Safety check for None
            if volume is None:
                volume = 0.0
            
            # Add volume to history
            self._output_volume_history.append(volume)
            
            # Clear canvas
            self.output_canvas.delete("all")
            
            canvas_width = 700
            canvas_height = 80
            
            # Draw background grid
            # Horizontal center line
            self.output_canvas.create_line(
                0, canvas_height / 2,
                canvas_width, canvas_height / 2,
                fill="#374151",
                dash=(2, 4)
            )
            
            # Draw waveform
            if len(self._output_volume_history) > 1:
                points = []
                x_step = canvas_width / (len(self._output_volume_history) - 1)
                
                for i, vol in enumerate(self._output_volume_history):
                    x = i * x_step
                    # Center the waveform (0.5 is middle, volume range 0-1)
                    y = canvas_height / 2 - (vol - 0.5) * canvas_height * 0.8
                    points.append((x, y))
                
                # Draw line through all points
                for i in range(len(points) - 1):
                    x1, y1 = points[i]
                    x2, y2 = points[i + 1]
                    self.output_canvas.create_line(
                        x1, y1, x2, y2,
                        fill="#22c55e",
                        width=2
                    )
            
            # Draw current volume level as a vertical bar on the right
            current_y = canvas_height / 2 - (volume - 0.5) * canvas_height * 0.8
            self.output_canvas.create_oval(
                canvas_width - 6, current_y - 4,
                canvas_width - 2, current_y + 4,
                fill="#ef4444",
                outline=""
            )
            
        except Exception as e:
            print(f"[MainWindow] Error updating output volume graph: {e}")
    
    def _refresh_audio_devices(self):
        """Refresh list of available audio devices"""
        devices = self.controller.get_available_audio_devices()
        
        if not devices:
            self.audio_device_combo.configure(values=["No devices found"])
            self.audio_device_combo.set("No devices found")
            return
        
        # Create device list with names
        device_names = []
        default_device = None
        current_device = self.config.get('audio_device_index')
        
        for device in devices:
            name = device['name']
            if device['default']:
                name += " (Default)"
                if current_device is None:
                    default_device = name
            device_names.append(name)
        
        self.audio_device_combo.configure(values=device_names)
        
        # Set current selection
        if current_device is not None and current_device < len(device_names):
            self.audio_device_combo.set(device_names[current_device])
        elif default_device:
            self.audio_device_combo.set(default_device)
        elif device_names:
            self.audio_device_combo.set(device_names[0])
        
        # Store device list for lookup
        self._audio_devices = devices
    
    def _on_audio_device_change(self, selected_name: str):
        """Handle audio device selection change"""
        if not hasattr(self, '_audio_devices'):
            return
        
        # Find device index from name
        for device in self._audio_devices:
            name = device['name']
            if device['default']:
                name += " (Default)"
            
            if name == selected_name:
                print(f"[MainWindow] Selected audio device: {name} (index {device['index']})")
                self.controller.set_audio_device(device['index'])
                break
    
    def _disconnect_rodecaster(self):
        """Disconnect from Rodecaster"""
        self.controller.disconnect_rodecaster()
    
    def _disconnect_hue(self):
        """Disconnect from Hue"""
        self.controller.disconnect_hue()
    
    def _update_status(self, message: str):
        """Update status bar message"""
        self.status_label.configure(text=message)
    
    def _on_closing(self):
        """Handle window close - minimize to tray instead"""
        if TRAY_AVAILABLE and self.tray_icon:
            self.withdraw()  # Hide window
        else:
            self._quit_app()
    
    def _create_tray_icon(self):
        """Create system tray icon"""
        if not TRAY_AVAILABLE:
            return
        
        # Create a simple icon
        icon_image = Image.new('RGB', (64, 64), color='#2563eb')
        draw = ImageDraw.Draw(icon_image)
        # Draw "RH" for Rodecaster Hue
        draw.text((10, 20), "RH", fill='white')
        
        # Create menu
        menu = pystray.Menu(
            pystray.MenuItem('Show', self._show_window, default=True),
            pystray.MenuItem('Hide', self._hide_window),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem('Exit', self._quit_app)
        )
        
        # Create tray icon
        self.tray_icon = pystray.Icon(
            "rodecaster_hue",
            icon_image,
            "Rodecaster Hue",
            menu
        )
        
        # Start tray icon in background thread
        threading.Thread(target=self.tray_icon.run, daemon=True).start()
    
    def _show_window(self, icon=None, item=None):
        """Show the main window"""
        self.after(0, self._show_window_impl)
    
    def _show_window_impl(self):
        """Show window implementation (must run in main thread)"""
        self.deiconify()
        self.lift()
        self.focus_force()
    
    def _hide_window(self, icon=None, item=None):
        """Hide the main window to tray"""
        self.withdraw()
    
    def _quit_app(self, icon=None, item=None):
        """Quit the application completely"""
        # Save window geometry
        self.config.set('window_geometry', self.geometry())
        self.config.save()
        
        # Cleanup
        self.controller.cleanup()
        
        # Stop tray icon
        if self.tray_icon:
            self.tray_icon.stop()
        
        # Close window
        self.destroy()
        sys.exit(0)


def main():
    """Main entry point"""
    app = MainWindow()
    app.mainloop()


if __name__ == "__main__":
    main()
