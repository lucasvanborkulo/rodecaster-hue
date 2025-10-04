# Rodecaster Hue - Build Instructions

## Building the Windows Executable

### Requirements
- Python 3.8+
- All dependencies installed (`pip install -r requirements.txt`)

### Build Steps

1. **Install PyInstaller** (if not already installed):
   ```powershell
   pip install pyinstaller
   ```

2. **Run the build script**:
   ```powershell
   python build.py
   ```

3. **Find the executable**:
   - Location: `dist\RodecasterHue.exe`
   - This is a standalone executable that can be distributed

### Manual Build (Alternative)

If the build script doesn't work, you can build manually:

```powershell
pyinstaller --clean --noconfirm RodecasterHue.spec
```

## Creating an Icon (Optional)

To add a custom icon to the executable:

1. Create or find a 256x256 PNG icon
2. Convert to .ico format (use an online converter or tool like GIMP)
3. Save as `icon.ico` in the project root
4. Rebuild using the build script

The spec file is already configured to use `icon.ico` if it exists.

## Distribution

The executable in `dist\RodecasterHue.exe` is completely standalone and can be:
- Copied to any Windows 10/11 computer
- Distributed without Python installation
- Run directly without setup

### Notes
- First launch will be slower as Windows Defender scans the file
- Users may need to allow the app through Windows Firewall for network features
- Config file will be created in the same directory as the executable
