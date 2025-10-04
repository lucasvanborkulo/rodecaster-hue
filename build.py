# Build script for creating Windows executable
# Run this with: python build.py

import os
import sys
import subprocess

def build_exe():
    """Build Windows executable using PyInstaller"""
    
    print("=" * 60)
    print("Building Rodecaster Hue Windows Executable")
    print("=" * 60)
    
    # Check if PyInstaller is installed
    try:
        import PyInstaller
        print(f"✓ PyInstaller {PyInstaller.__version__} found")
    except ImportError:
        print("✗ PyInstaller not found. Installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
        print("✓ PyInstaller installed")
    
    # Run PyInstaller
    print("\nBuilding executable...")
    cmd = [
        "pyinstaller",
        "--clean",
        "--noconfirm",
        "RodecasterHue.spec"
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.returncode == 0:
        print("\n" + "=" * 60)
        print("✓ BUILD SUCCESSFUL!")
        print("=" * 60)
        print("\nExecutable location: dist\\RodecasterHue.exe")
        print("\nYou can now:")
        print("  1. Run the executable: dist\\RodecasterHue.exe")
        print("  2. Distribute the .exe file to other computers")
        print("  3. Create a shortcut on your desktop")
    else:
        print("\n" + "=" * 60)
        print("✗ BUILD FAILED")
        print("=" * 60)
        print("\nError output:")
        print(result.stderr)
        return False
    
    return True

if __name__ == "__main__":
    success = build_exe()
    sys.exit(0 if success else 1)
