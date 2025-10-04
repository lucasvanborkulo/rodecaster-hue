# 🎚️ Rodecaster Hue

**Control Philips Hue lights with your Rodecaster Pro audio mixer**

A professional Windows application that transforms your Rodecaster Pro volume sliders into real-time Philips Hue light controls. Features a modern GUI with audio-reactive party mode, system tray integration, and auto-start capabilities.

![Version](https://img.shields.io/badge/version-1.0.0-blue)
![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![Platform](https://img.shields.io/badge/platform-Windows-blue)
![License](https://img.shields.io/badge/license-MIT-green)

## ✨ Features

### 🎛️ Slider Controls
- **Line 2 (Brightness)**: Control light brightness (0-100%)
- **Line 3 (Color)**: Full color spectrum control (360° Hue color wheel)
- **Line 4 (Party Mode)**: Audio-reactive lighting effects
  - Slider at 0%: Normal control mode
  - Slider 1-100%: Party mode with adjustable intensity
  - Real-time audio analysis from system audio
  - Dynamic color effects synced to music
  - Beat detection for flash effects
  - Bass, mid, and treble frequency-reactive colors

### 🖥️ Modern GUI
- Real-time connection status indicators
- Live slider value visualization with progress bars
- Audio spectrum analyzer with frequency bands
- Configurable settings with persistent storage
- Professional dark/light theme support
- **System tray integration** - minimize to tray
- **Auto-start on Windows boot** - optional

### 🎉 Party Mode Features
- Real-time audio spectrum visualization
- BPM detection and display
- Output volume monitoring
- Beat-synchronized color changes
- Frequency-based color mapping
- Configurable intensity control

### ⚙️ Production Features
- **Windows Executable**: Standalone .exe file (no Python required)
- **System Tray Icon**: Minimize to tray, quick access menu
- **Auto-Start**: Optional automatic startup with Windows
- **Persistent Configuration**: All settings saved automatically
- **Auto-Calibration**: Automatic detection of MIDI controls
- **Auto-Reconnect**: Automatic device reconnection on startup

## 🚀 Quick Start

### For Users (Executable)

1. **Download** `RodecasterHue.exe` from the [Releases](../../releases) page
2. **Run** the executable - no installation required!
3. **Connect** your Rodecaster Pro via USB
4. **Configure** your Philips Hue Bridge (first time only)
5. **Calibrate** sliders (first time only)
6. **Enable** control and enjoy!

### For Developers

#### Prerequisites
- **Windows 10/11**
- **Python 3.8 or higher**
- **Rodecaster Pro** (connected via USB with MIDI enabled)
- **Philips Hue Bridge** (on same network)

#### Installation

1. **Clone the repository:**
   ```powershell
   git clone https://github.com/lucasvanborkulo/rodecaster-hue.git
   cd rodecaster-hue
   ```

2. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Run the application:**
   ```powershell
   python app.py
   ```

#### Building the Executable

To create a standalone Windows executable:

```powershell
python build.py
```

The executable will be created in the `dist/` folder.

## 📖 Usage Guide

### First-Time Setup

1. **Launch the app** (either the .exe or `python app.py`)
2. **Connect Rodecaster Pro:**
   - Enable MIDI on your Rodecaster Pro
   - Click "Connect" in the Rodecaster section
3. **Connect Philips Hue:**
   - Click "Discover & Connect" in the Hue section
   - Press the button on your Hue Bridge when prompted
   - Select your Entertainment Area
4. **Calibrate Sliders:**
   - Click "Start Calibration"
   - Move each slider one at a time (at least 30 points)
   - Order: Line 2 → Line 3 → Line 4
   - Click "Stop Calibration" when done
5. **Enable Control:**
   - Click "Enable Control" to start controlling lights

### Daily Use

Once configured, the app will:
- ✅ Auto-connect to Rodecaster Pro on startup
- ✅ Auto-connect to Hue Bridge
- ✅ Remember calibration settings
- ✅ Run in system tray (minimize to hide)
- ✅ Auto-start with Windows (if enabled)

### Party Mode Tips

- **Intensity**: Slide Line 4 up to increase party mode intensity
- **Brightness**: Line 2 still controls base brightness in party mode
- **Audio Device**: Select your audio output device in settings
- **Best Results**: Use music with strong beats and varied frequencies

## 🏗️ Project Structure

```
rodecaster-hue/
├── app.py                          # Application launcher
├── build.py                        # Executable builder script
├── RodecasterHue.spec             # PyInstaller configuration
├── version_info.txt               # Version information for .exe
├── requirements.txt               # Python dependencies
├── config.json                    # User settings (auto-generated)
├── README.md                      # This file
├── LICENSE                        # MIT License
│
└── src/
    ├── models/                    # Business logic & data models
    │   ├── rodecaster_midi.py    # MIDI communication
    │   ├── hue_bridge.py         # Hue Bridge interface
    │   ├── audio_analyzer.py     # Audio processing
    │   └── audio_reactive_engine.py  # Audio-to-light effects
    │
    ├── controllers/               # Application controllers
    │   └── app_controller.py     # Main coordinator
    │
    ├── views/                     # User interface
    │   ├── main_window.py        # Main GUI window
    │   └── hue_discovery_dialog.py  # Hue setup dialog
    │
    └── utils/                     # Utilities
        ├── config.py             # Configuration manager
        └── autostart.py          # Windows auto-start
```

## 🔧 Technical Details

### MIDI Communication
- Uses pygame.midi for cross-platform MIDI support
- Automatic CC mapping detection during calibration
- Real-time slider value polling
- Reconnection handling

### Audio Processing
- WASAPI Loopback for system audio capture
- FFT-based frequency analysis
- Beat detection algorithm
- BPM estimation
- Real-time spectrum visualization

### Hue Integration
- Philips Hue Entertainment API
- Rate-limited updates for API compliance
- Multi-light synchronization
- Color palette management

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Inspired by professional audio visualization systems like LedFx
- Built with [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) for modern UI
- Uses [phue](https://github.com/studioimaginaire/phue) for Hue Bridge communication

## 👨‍💻 Author

**Lucas van Borkulo**

Made with ❤️ for the Rodecaster and Hue communities

## 📞 Support

If you encounter issues:
1. Check that MIDI is enabled on your Rodecaster Pro
2. Verify your Hue Bridge is on the same network
3. Try recalibrating the sliders
4. Check the [Issues](../../issues) page for similar problems

---

⭐ If you like this project, please consider giving it a star on GitHub!

Or with virtual environment:
```powershell
.\.venv\Scripts\python.exe app.py
```

## 📖 Usage Guide

### First Time Setup

1. **Launch the application**
   - Run `python app.py`
   - The GUI window will open

2. **Configure Hue Bridge**
   - Enter your Hue Bridge IP address in the Settings section
   - Click "Save" to store the IP
   - Click "Connect" in the Philips Hue panel
   - **Important**: When prompted, press the button on top of your Hue Bridge
   - The status will turn green when connected

3. **Connect Rodecaster Pro**
   - Click "Connect" in the Rodecaster Pro panel
   - The application will automatically detect your device
   - Status will turn green when connected

4. **Start controlling lights!**
   - Move Line 2 slider to adjust brightness
   - Move Line 3 slider to change colors
   - Watch the real-time updates in the GUI

### GUI Overview

#### Connection Panels
- **🎚️ Rodecaster Pro Panel**: Shows connection status and device info
- **💡 Philips Hue Panel**: Shows bridge connection status and light count

#### Slider Values Display
Real-time visualization of fader positions:
- **Line 2 - Brightness**: Controls light brightness (1-254)
- **Line 3 - Color (Hue)**: Controls color across spectrum (0-65535)
- **Line 4 - Reserved**: Not yet implemented

#### Settings Panel
- **Hue Bridge IP**: Enter and save your bridge's IP address
- **Target Light**: Select specific light or "All Lights"
- **Refresh**: Update available lights list

#### Status Bar
Shows current application status and last action

### Selecting Lights

1. **Connect to Hue Bridge** first
2. **Click "Refresh"** to load available lights
3. **Select from dropdown**:
   - "All Lights" - Controls all lights simultaneously
   - Individual light names - Controls specific light

### Color Spectrum Mapping

Line 3 slider position → Color:
- **0%** → Red
- **12.5%** → Orange
- **25%** → Yellow
- **37.5%** → Green-Yellow
- **50%** → Green
- **62.5%** → Cyan
- **75%** → Blue
- **87.5%** → Purple
- **100%** → Red (full circle)

Colors are rendered at full saturation for maximum vibrancy.

## ⚙️ Configuration

Settings are automatically saved to `config.json` in the project root.

### Default Configuration

```json
{
  "hue_bridge_ip": "",
  "hue_light_name": null,
  "rodecaster_vendor_id": "0x19f7",
  "rodecaster_product_id": "0x0014",
  "update_interval_ms": 50,
  "brightness_threshold": 2,
  "hue_threshold": 500,
  "transition_time": 1,
  "slider_2_enabled": true,
  "slider_3_enabled": true,
  "slider_4_enabled": false,
  "theme": "dark",
  "window_geometry": "900x700"
}
```

### Advanced Settings

Edit `config.json` to customize:

- **update_interval_ms**: How often to check for updates (50ms = 20Hz)
- **brightness_threshold**: Minimum brightness change to trigger update (2)
- **hue_threshold**: Minimum hue change to trigger update (500)
- **transition_time**: Light transition speed in 100ms units (1 = 100ms)
- **theme**: "dark" or "light"

## 🔧 Troubleshooting

### Rodecaster Not Detected

**Problem**: "Rodecaster Pro not found" message

**Solutions**:
1. Check USB connection
2. Try different USB port
3. Restart the application
4. Check Windows Device Manager for HID devices
5. Use `legacy/discover_rodecaster.py` to debug HID data

### Hue Bridge Connection Failed

**Problem**: Can't connect to Hue Bridge

**Solutions**:
1. Verify IP address is correct
2. Ensure computer and bridge are on same network
3. Press the button on bridge when prompted
4. Check firewall settings
5. Use `legacy/test_hue_connection.py` to test connection

### Sliders Not Responding

**Problem**: Moving sliders doesn't control lights

**Solutions**:
1. Verify both connections are green (connected)
2. Check target light is selected
3. Try refreshing lights list
4. Check `config.json` - ensure sliders are enabled
5. Run `legacy/discover_rodecaster.py` to verify HID data format

### Lights Update Slowly

**Problem**: Delay between slider movement and light change

**Solutions**:
1. Reduce `update_interval_ms` in config.json (but not below 30)
2. Reduce `transition_time` for faster changes
3. Lower `brightness_threshold` and `hue_threshold`
4. Check network latency to Hue Bridge

## 🛠️ Development

### Project Architecture

The application follows **Model-View-Controller (MVC)** architecture with clear separation of concerns:

**Models** (`src/models/`):
- `rodecaster.py`: HID device communication, status management
- `hue_bridge.py`: Philips Hue API wrapper, light control logic

**Views** (`src/views/`):
- `main_window.py`: GUI implementation using CustomTkinter

**Controllers** (`src/controllers/`):
- `app_controller.py`: Coordinates models and views, handles business logic

**Utils** (`src/utils/`):
- `config.py`: Configuration persistence and management

### Key Design Patterns

- **Observer Pattern**: Callbacks for status changes and data updates
- **Singleton Pattern**: Single configuration instance
- **Facade Pattern**: Simplified interfaces for complex subsystems
- **Strategy Pattern**: Pluggable slider value mappings

### Extending the Application

#### Adding Slider 4 Support

1. Enable in `config.json`: `"slider_4_enabled": true`
2. Edit `app_controller.py` to handle slider 4 data
3. Add mapping function in `hue_bridge.py`
4. Update GUI to show slider 4 status

#### Supporting Other Devices

1. Create new model class in `src/models/`
2. Implement same interface as `RodecasterDevice`
3. Update `app_controller.py` to use new device class
4. Configure vendor/product IDs in config

## 📚 Technical Details

### Rodecaster Pro Communication

- **Protocol**: USB HID (Human Interface Device)
- **Vendor ID**: `0x19f7` (RODE Microphones)
- **Product ID**: `0x0011` (Rodecaster Pro - Gen 1) or `0x0014` (Rodecaster Pro - Variant)
- **Data Format**: Raw HID reports (device-specific)

**Note**: The application is configured for Product ID `0x0011` (original Rodecaster Pro). If you have a different model and connection fails, run `legacy/discover_rodecaster.py` to find your device's Product ID, then update it in Settings or `config.json`.

The exact byte positions for slider data may require adjustment based on your device. Use `discover_rodecaster.py` to analyze HID reports.

### Philips Hue API

- **Protocol**: HTTP REST API over local network
- **Authentication**: Link button pairing
- **Color Space**: HSB (Hue, Saturation, Brightness)
  - Hue: 0-65535 (0-360° mapped)
  - Saturation: 0-254
  - Brightness: 1-254 (0 = off)

### Performance

- **Update Rate**: ~20 updates/second (configurable)
- **Latency**: <100ms typical (network dependent)
- **CPU Usage**: <5% on modern systems
- **Memory**: ~50MB typical

## 🧰 Legacy Tools

The `legacy/` directory contains original CLI scripts:

- **`rodecaster_hue_controller.py`**: Original command-line version
- **`discover_rodecaster.py`**: HID device discovery and debugging
- **`test_hue_connection.py`**: Hue Bridge connection testing

These are useful for debugging and development.

## 📄 License

This project is provided as-is for personal use.

## 🙏 Acknowledgments

- RODE Microphones for the Rodecaster Pro
- Philips for the Hue lighting system
- CustomTkinter for the modern GUI framework
- pywinusb for HID communication on Windows

## 📞 Support

For issues or questions:
1. Check the Troubleshooting section above
2. Run legacy diagnostic scripts
3. Check HID data format with `discover_rodecaster.py`
4. Verify Hue connection with `test_hue_connection.py`

---

**Version**: 2.0.0  
**Author**: Rodecaster Hue Controller Project  
**Last Updated**: October 2025
