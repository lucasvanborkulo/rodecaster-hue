"""
Windows Auto-start Utility
Manages Windows startup registry entry
"""

import os
import sys
import winreg


class WindowsAutoStart:
    """Manages Windows startup registry for auto-start"""
    
    REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
    APP_NAME = "RodecasterHue"
    
    @staticmethod
    def is_enabled() -> bool:
        """Check if auto-start is enabled"""
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                WindowsAutoStart.REG_PATH,
                0,
                winreg.KEY_READ
            )
            try:
                value, _ = winreg.QueryValueEx(key, WindowsAutoStart.APP_NAME)
                winreg.CloseKey(key)
                return True
            except FileNotFoundError:
                winreg.CloseKey(key)
                return False
        except Exception as e:
            print(f"[AutoStart] Error checking status: {e}")
            return False
    
    @staticmethod
    def enable() -> bool:
        """Enable auto-start on Windows boot"""
        try:
            # Get executable path
            if getattr(sys, 'frozen', False):
                # Running as compiled executable
                exe_path = sys.executable
            else:
                # Running as script - use pythonw to hide console
                exe_path = f'pythonw "{os.path.abspath(sys.argv[0])}"'
            
            # Open registry key
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                WindowsAutoStart.REG_PATH,
                0,
                winreg.KEY_WRITE
            )
            
            # Set value
            winreg.SetValueEx(
                key,
                WindowsAutoStart.APP_NAME,
                0,
                winreg.REG_SZ,
                exe_path
            )
            
            winreg.CloseKey(key)
            print(f"[AutoStart] Enabled: {exe_path}")
            return True
            
        except Exception as e:
            print(f"[AutoStart] Error enabling: {e}")
            return False
    
    @staticmethod
    def disable() -> bool:
        """Disable auto-start on Windows boot"""
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                WindowsAutoStart.REG_PATH,
                0,
                winreg.KEY_WRITE
            )
            
            try:
                winreg.DeleteValue(key, WindowsAutoStart.APP_NAME)
                print("[AutoStart] Disabled")
                result = True
            except FileNotFoundError:
                # Already disabled
                result = True
            
            winreg.CloseKey(key)
            return result
            
        except Exception as e:
            print(f"[AutoStart] Error disabling: {e}")
            return False
