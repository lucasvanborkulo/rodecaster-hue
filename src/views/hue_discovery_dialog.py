"""
Philips Hue Bridge Discovery Dialog
Auto-discovers Hue bridges and entertainment areas
"""

import customtkinter as ctk
from tkinter import messagebox
from typing import Optional, List, Dict, Callable
import threading
import requests
import json
import time


class HueDiscoveryDialog(ctk.CTkToplevel):
    """Dialog for discovering and configuring Philips Hue bridges"""
    
    def __init__(self, parent, on_configure: Callable[[str, str, str], None]):
        """
        Initialize discovery dialog
        
        Args:
            parent: Parent window
            on_configure: Callback(bridge_ip, username, entertainment_area_id) when configured
        """
        super().__init__(parent)
        
        self.on_configure = on_configure
        self.discovered_bridges: List[Dict] = []
        self.selected_bridge_ip: Optional[str] = None
        self.username: Optional[str] = None
        self.entertainment_areas: List[Dict] = []
        self.last_click_time: Dict[str, float] = {}  # Track double-clicks
        self.double_click_threshold = 0.5  # seconds
        
        # Set up window
        self.title("Configure Philips Hue")
        self.geometry("650x700")
        self.resizable(True, True)
        self.minsize(600, 600)
        
        # Make modal
        self.transient(parent)
        self.grab_set()
        
        # Create UI
        self._create_ui()
        
        # Auto-start discovery
        self.after(500, self._start_discovery)
    
    def _create_ui(self):
        """Create the user interface"""
        # Main container
        main_frame = ctk.CTkFrame(self)
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Title
        title = ctk.CTkLabel(
            main_frame,
            text="🔍 Discover Philips Hue Bridge",
            font=ctk.CTkFont(size=20, weight="bold")
        )
        title.pack(pady=(0, 20))
        
        # Status label
        self.status_label = ctk.CTkLabel(
            main_frame,
            text="Scanning network for Hue bridges...",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.status_label.pack(pady=(0, 10))
        
        # Progress bar
        self.progress_bar = ctk.CTkProgressBar(main_frame, mode="indeterminate")
        self.progress_bar.pack(fill="x", pady=(0, 20))
        self.progress_bar.start()
        
        # Bridges section
        bridges_label = ctk.CTkLabel(
            main_frame,
            text="Available Bridges:",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w"
        )
        bridges_label.pack(fill="x", pady=(10, 5))
        
        # Bridges list frame
        self.bridges_frame = ctk.CTkScrollableFrame(main_frame, height=120)
        self.bridges_frame.pack(fill="x", pady=(0, 10))
        
        # Connect button
        self.connect_button = ctk.CTkButton(
            main_frame,
            text="Connect to Selected Bridge",
            command=self._connect_bridge,
            state="disabled"
        )
        self.connect_button.pack(pady=(10, 5))
        
        # Entertainment areas section (hidden initially)
        self.areas_container = ctk.CTkFrame(main_frame)
        
        areas_label = ctk.CTkLabel(
            self.areas_container,
            text="Select Entertainment Area:",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w"
        )
        areas_label.pack(fill="x", pady=(10, 5))
        
        self.areas_frame = ctk.CTkScrollableFrame(self.areas_container, height=200)
        self.areas_frame.pack(fill="both", expand=True, pady=(0, 10))
        
        # Use button
        self.use_button = ctk.CTkButton(
            self.areas_container,
            text="Use Selected Area",
            command=self._use_selected_area,
            state="disabled"
        )
        self.use_button.pack(pady=(10, 5))
        
        # Manual entry section
        manual_frame = ctk.CTkFrame(main_frame)
        manual_frame.pack(fill="x", pady=(20, 0))
        
        manual_label = ctk.CTkLabel(
            manual_frame,
            text="Or enter bridge IP manually:",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        manual_label.pack(pady=(5, 5))
        
        manual_entry_frame = ctk.CTkFrame(manual_frame, fg_color="transparent")
        manual_entry_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        self.manual_ip_entry = ctk.CTkEntry(
            manual_entry_frame,
            placeholder_text="e.g., 192.168.1.100",
            width=200
        )
        self.manual_ip_entry.pack(side="left", padx=(0, 10))
        
        manual_connect_btn = ctk.CTkButton(
            manual_entry_frame,
            text="Connect",
            command=self._connect_manual,
            width=100
        )
        manual_connect_btn.pack(side="left")
    
    def _start_discovery(self):
        """Start bridge discovery in background thread"""
        threading.Thread(target=self._discover_bridges, daemon=True).start()
    
    def _discover_bridges(self):
        """Discover Hue bridges on the network"""
        try:
            # Use Philips Hue discovery service
            response = requests.get("https://discovery.meethue.com/", timeout=5)
            
            if response.status_code == 200:
                bridges = response.json()
                self.discovered_bridges = bridges
                
                # Update UI on main thread
                self.after(0, self._update_bridges_list)
            else:
                self.after(0, lambda: self._show_error("Discovery service unavailable"))
                
        except requests.RequestException as e:
            self.after(0, lambda: self._show_error(f"Network error: {str(e)}"))
    
    def _update_bridges_list(self):
        """Update the bridges list in UI"""
        self.progress_bar.stop()
        self.progress_bar.pack_forget()
        
        # Clear existing items
        for widget in self.bridges_frame.winfo_children():
            widget.destroy()
        
        if not self.discovered_bridges:
            self.status_label.configure(
                text="No bridges found. Try manual entry below.",
                text_color="orange"
            )
            return
        
        self.status_label.configure(
            text=f"Found {len(self.discovered_bridges)} bridge(s). Select one to connect.",
            text_color="green"
        )
        
        # Add bridge buttons
        for bridge in self.discovered_bridges:
            bridge_ip = bridge.get('internalipaddress', 'Unknown')
            bridge_id = bridge.get('id', 'Unknown')
            
            btn = ctk.CTkButton(
                self.bridges_frame,
                text=f"🌉 Bridge at {bridge_ip}\nID: {bridge_id[:16]}...",
                command=lambda ip=bridge_ip: self._select_bridge(ip),
                height=50
            )
            btn.pack(fill="x", pady=5)
    
    def _select_bridge(self, bridge_ip: str):
        """Select a bridge for connection"""
        self.selected_bridge_ip = bridge_ip
        self.connect_button.configure(state="normal")
        self.status_label.configure(
            text=f"Selected bridge: {bridge_ip}",
            text_color="blue"
        )
    
    def _connect_bridge(self):
        """Connect to selected bridge"""
        if not self.selected_bridge_ip:
            messagebox.showwarning("No Selection", "Please select a bridge first")
            return
        
        self._attempt_connection(self.selected_bridge_ip)
    
    def _connect_manual(self):
        """Connect using manual IP entry"""
        ip = self.manual_ip_entry.get().strip()
        if not ip:
            messagebox.showwarning("No IP", "Please enter a bridge IP address")
            return
        
        self._attempt_connection(ip)
    
    def _attempt_connection(self, bridge_ip: str):
        """Attempt to connect to a bridge"""
        self.status_label.configure(
            text="Connecting to bridge...",
            text_color="gray"
        )
        self.connect_button.configure(state="disabled")
        
        # Run connection in background
        threading.Thread(
            target=self._connect_thread,
            args=(bridge_ip,),
            daemon=True
        ).start()
    
    def _connect_thread(self, bridge_ip: str):
        """Connect to bridge in background thread"""
        try:
            # Try to create/get username
            url = f"http://{bridge_ip}/api"
            data = {"devicetype": "rodecaster_hue_controller#desktop"}
            
            response = requests.post(url, json=data, timeout=5)
            result = response.json()
            
            if response.status_code == 200 and len(result) > 0:
                if 'error' in result[0]:
                    error = result[0]['error']
                    if error['type'] == 101:  # Link button not pressed
                        self.after(0, lambda: self._request_button_press(bridge_ip))
                    else:
                        self.after(0, lambda: self._show_error(error['description']))
                elif 'success' in result[0]:
                    self.username = result[0]['success']['username']
                    self.after(0, lambda: self._load_entertainment_areas(bridge_ip))
                else:
                    self.after(0, lambda: self._show_error("Unexpected response from bridge"))
            else:
                self.after(0, lambda: self._show_error("Failed to connect to bridge"))
                
        except requests.RequestException as e:
            self.after(0, lambda: self._show_error(f"Connection error: {str(e)}"))
    
    def _request_button_press(self, bridge_ip: str):
        """Request user to press bridge button"""
        self.status_label.configure(
            text="⚠️ Press the button on your Hue Bridge, then click 'Retry'",
            text_color="orange"
        )
        self.connect_button.configure(
            text="Retry Connection",
            state="normal",
            command=lambda: self._attempt_connection(bridge_ip)
        )
    
    def _load_entertainment_areas(self, bridge_ip: str):
        """Load entertainment areas from bridge"""
        self.status_label.configure(
            text="Connected! Loading entertainment areas...",
            text_color="green"
        )
        
        threading.Thread(
            target=self._load_areas_thread,
            args=(bridge_ip,),
            daemon=True
        ).start()
    
    def _load_areas_thread(self, bridge_ip: str):
        """Load entertainment areas in background"""
        try:
            url = f"http://{bridge_ip}/api/{self.username}/groups"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                groups = response.json()
                
                # Filter entertainment areas
                self.entertainment_areas = []
                for group_id, group_data in groups.items():
                    if group_data.get('type') == 'Entertainment':
                        self.entertainment_areas.append({
                            'id': group_id,
                            'name': group_data.get('name', 'Unnamed Area'),
                            'lights': group_data.get('lights', [])
                        })
                
                self.after(0, self._update_areas_list)
            else:
                self.after(0, lambda: self._show_error("Failed to load entertainment areas"))
                
        except requests.RequestException as e:
            self.after(0, lambda: self._show_error(f"Error loading areas: {str(e)}"))
    
    def _update_areas_list(self):
        """Update entertainment areas list"""
        print(f"[DEBUG] _update_areas_list called with {len(self.entertainment_areas)} areas")
        
        # Clear existing
        for widget in self.areas_frame.winfo_children():
            widget.destroy()
        
        if not self.entertainment_areas:
            self.status_label.configure(
                text="No entertainment areas found. Create one in the Hue app first.",
                text_color="orange"
            )
            # Hide areas container if no areas
            self.areas_container.pack_forget()
            print("[DEBUG] No entertainment areas found")
            return
        
        # IMPORTANT: Show areas container FIRST before adding widgets
        self.areas_container.pack(fill="both", expand=True, pady=(20, 0))
        print(f"[DEBUG] Areas container packed, adding {len(self.entertainment_areas)} buttons")
        
        self.status_label.configure(
            text=f"Found {len(self.entertainment_areas)} entertainment area(s). Select one:",
            text_color="green"
        )
        
        # Add area buttons
        self.selected_area_id = None
        for i, area in enumerate(self.entertainment_areas):
            area_id = area['id']
            area_name = area['name']
            light_count = len(area['lights'])
            
            print(f"[DEBUG] Creating button {i+1}: {area_name} (ID: {area_id}, Lights: {light_count})")
            
            btn = ctk.CTkButton(
                self.areas_frame,
                text=f"🎭 {area_name}\n{light_count} light(s)",
                command=lambda aid=area_id, aname=area_name: self._select_area(aid, aname),
                height=50,
                fg_color="#1f538d",
                hover_color="#2563eb"
            )
            btn.pack(fill="x", pady=5)
        
        print("[DEBUG] All area buttons created and packed")
    
    def _select_area(self, area_id: str, area_name: str):
        """Select an entertainment area and blink the lights. Double-click to confirm."""
        import time as time_module
        current_time = time_module.time()
        
        # Check for double-click
        if area_id in self.last_click_time:
            time_since_last_click = current_time - self.last_click_time[area_id]
            if time_since_last_click < self.double_click_threshold:
                # Double-click detected - auto-confirm and close
                print(f"[DEBUG] Double-click detected on {area_name}, auto-confirming")
                self.selected_area_id = area_id
                self._use_selected_area()
                return
        
        # Update last click time
        self.last_click_time[area_id] = current_time
        
        # Single click - select and blink
        self.selected_area_id = area_id
        self.use_button.configure(state="normal")
        
        self.status_label.configure(
            text=f"Selected: {area_name} - Blinking lights... (Double-click to confirm)",
            text_color="blue"
        )
        
        # Blink the lights in the area
        threading.Thread(
            target=self._blink_area_lights,
            args=(area_id, area_name),
            daemon=True
        ).start()
    
    def _blink_area_lights(self, area_id: str, area_name: str):
        """Blink lights in the selected entertainment area"""
        try:
            # Get lights in the area
            area = next((a for a in self.entertainment_areas if a['id'] == area_id), None)
            if not area:
                return
            
            light_ids = area['lights']
            
            # Blink pattern: off -> on -> off -> on (like Hue does)
            for i in range(3):
                # Turn off
                for light_id in light_ids:
                    url = f"http://{self.selected_bridge_ip}/api/{self.username}/lights/{light_id}/state"
                    requests.put(url, json={"on": False}, timeout=1)
                
                time.sleep(0.3)
                
                # Turn on
                for light_id in light_ids:
                    url = f"http://{self.selected_bridge_ip}/api/{self.username}/lights/{light_id}/state"
                    requests.put(url, json={"on": True}, timeout=1)
                
                time.sleep(0.3)
            
            # Update status on main thread
            self.after(0, lambda: self.status_label.configure(
                text=f"✓ {area_name} selected and verified",
                text_color="green"
            ))
            
        except Exception as e:
            self.after(0, lambda: self.status_label.configure(
                text=f"Could not blink lights: {str(e)}",
                text_color="orange"
            ))
    
    def _use_selected_area(self):
        """Use the selected entertainment area"""
        if not self.selected_area_id:
            messagebox.showwarning("No Selection", "Please select an entertainment area")
            return
        
        # Call callback with configuration
        self.on_configure(
            self.selected_bridge_ip,
            self.username,
            self.selected_area_id
        )
        
        # Close dialog
        self.destroy()
    
    def _show_error(self, message: str):
        """Show error message"""
        self.status_label.configure(
            text=f"❌ {message}",
            text_color="red"
        )
        self.connect_button.configure(state="normal")
