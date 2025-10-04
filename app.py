"""
Rodecaster Pro to Philips Hue Controller
Main application launcher
"""

import sys
import os

# Add src directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.views.main_window import main

if __name__ == "__main__":
    main()
