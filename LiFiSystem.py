import customtkinter as ctk
import cv2
import numpy as np
import time
import threading
import json
import zlib
import base64
import random
import sys
from datetime import datetime
from math import floor

# --- Configuration and Constants ---
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

PREAMBLE = "111100001010"
CHUNK_SIZE = 512 # Bytes per frame payload
KEY = 'LIFI_SECRET_KEY_2024' # Simplified AES Key

# --- Core Encoding/Decoding Logic ---

# 1. Manchester Encoding/Decoding
def manchester_encode(bits_str):
    """Converts a binary string ('0101') to a Manchester encoded list of integers [0, 1, 1, 0, ...]."""
    encoded = []
    for bit in bits_str:
        if bit == '0':
            encoded.extend([0, 1]) # 0 -> 01 (Low-High transition)
        else:
            encoded.extend([1, 0]) # 1 -> 10 (High-Low transition)
    return encoded

def manchester_decode(encoded_bits):
    """Decodes a list of Manchester-encoded bits back to a binary string."""
    decoded = ''
    for i in range(0, len(encoded_bits) - 1, 2):
        if encoded_bits[i] == 0 and encoded_bits[i + 1] == 1:
            decoded += '0'
        elif encoded_bits[i] == 1 and encoded_bits[i + 1] == 0:
            decoded += '1'
        else:
            decoded += '?' # Error/Violation
    return decoded

# 2. Utility Functions (CRC32, Binary/String Conversion, Simplified Encryption)

def crc32(data_str):
    """Calculates CRC32 checksum for a string."""
    # zlib.crc32 works on bytes, so encode the string
    return zlib.crc32(data_str.encode('utf-8')) & 0xFFFFFFFF

def string_to_binary(text):
    """Converts a string to a binary string ('0101...')"""
    return ''.join(format(ord(char), '08b') for char in text)

def binary_to_string(binary):
    """Converts a binary string ('0101...') to a readable string."""
    str_out = ''
    for i in range(0, len(binary), 8):
        byte = binary[i:i+8]
        if len(byte) == 8:
            str_out += chr(int(byte, 2))
    return str_out

def encrypt_payload(payload, use_encryption):
    """Simplified AES-GCM Encryption Simulation (XOR with key pattern)"""
    if not use_encryption:
        return payload
    
    encrypted = ''.join(
        chr(ord(payload[i]) ^ ord(KEY[i % len(KEY)]))
        for i in range(len(payload))
    )
    # Base64 encode for safe transmission of non-text characters
    return base64.b64encode(encrypted.encode('utf-8')).decode('utf-8')

def decrypt_payload(encrypted, use_encryption):
    """Simplified Decryption/Decoding"""
    if not use_encryption:
        return encrypted
    
    try:
        # Base64 decode
        decoded = base64.b64decode(encrypted).decode('utf-8')
    except:
        return encrypted # Failed base64 decoding (e.g., corruption)

    decrypted = ''.join(
        chr(ord(decoded[i]) ^ ord(KEY[i % len(KEY)]))
        for i in range(len(decoded))
    )
    return decrypted

# 3. Framing

def create_frame(payload, sequence_num, session_id, use_encryption):
    """Creates a full Li-Fi frame with header and CRC."""
    header = {
        "v": 1,
        "f": 1 if use_encryption else 0,
        "sid": session_id,
        "seq": sequence_num,
        "len": len(payload)
    }
    
    header_str = json.dumps(header, separators=(',', ':')) # Compact JSON
    frame_data = f"{header_str}|{payload}"
    checksum = crc32(frame_data)
    frame = f"PREAMBLE:{frame_data}:CRC:{checksum}"
    return frame

def parse_frame(frame_str):
    """Parses a full Li-Fi frame, checks CRC, and extracts header/payload."""
    try:
        if not frame_str.startswith('PREAMBLE:'):
            return None
        
        parts = frame_str.split(':CRC:')
        if len(parts) != 2:
            return None
            
        frame_data = parts[0].replace('PREAMBLE:', '')
        received_crc = int(parts[1])
        calculated_crc = crc32(frame_data)
        
        if received_crc != calculated_crc:
            return {'status': 'error', 'message': 'CRC mismatch - frame corrupted'}
            
        header_str, payload = frame_data.split('|', 1)
        header = json.loads(header_str)
        
        return {'status': 'success', 'header': header, 'payload': payload}
    except Exception as e:
        return {'status': 'error', 'message': f'Parsing error: {e}'}

# --- Main Application Class ---

class LiFiSystem(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        # --- App Setup ---
        self.title("LiFi Communication System (Python/OpenCV)")
        self.geometry("1000x800")
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- State Variables ---
        self.message = ctk.StringVar(value="")
        self.is_transmitting = False
        self.is_receiving = False
        self.transmit_progress = ctk.DoubleVar(value=0)
        self.receive_progress = ctk.DoubleVar(value=0)
        self.ber = ctk.DoubleVar(value=0)
        self.logs = []
        self.notifications = []
        self.received_messages = []
        self.roi_locked = False
        self.use_encryption = ctk.BooleanVar(value=False)
        self.half_bit_duration = ctk.IntVar(value=200) # ms
        self.flash_state = ctk.StringVar(value='black')

        # Li-Fi data buffers
        self.cap = None
        self.received_bits = []
        self.last_capture_time = 0
        self.transmit_thread = None
        self.receive_thread = None
        
        # --- UI Setup ---
        self.create_sidebar()
        self.create_main_content()
        self.bind("<Destroy>", self.on_close)

    def create_sidebar(self):
        # Sidebar for tabs
        self.sidebar_frame = ctk.CTkFrame(self, width=140, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, rowspan=4, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(4, weight=1)
        
        ctk.CTkLabel(self.sidebar_frame, text="LiFi System", font=ctk.CTkFont(size=20, weight="bold")).grid(row=0, column=0, padx=20, pady=(20, 10))
        
        self.transmit_button = ctk.CTkButton(self.sidebar_frame, text="Transmit", command=lambda: self.show_tab('transmit'), width=180)
        self.transmit_button.grid(row=1, column=0, padx=20, pady=10)
        
        self.receive_button = ctk.CTkButton(self.sidebar_frame, text="Receive", command=lambda: self.show_tab('receive'), width=180)
        self.receive_button.grid(row=2, column=0, padx=20, pady=10)
        
        self.logs_button = ctk.CTkButton(self.sidebar_frame, text="Logs", command=lambda: self.show_tab('logs'), width=180)
        self.logs_button.grid(row=3, column=0, padx=20, pady=10)

        # --- Settings at the bottom of the sidebar ---
        self.encryption_checkbox = ctk.CTkCheckBox(self.sidebar_frame, text="Encrypt (XOR)", variable=self.use_encryption)
        self.encryption_checkbox.grid(row=5, column=0, padx=20, pady=(10, 5), sticky="sw")
        
        ctk.CTkLabel(self.sidebar_frame, text="Half-bit Duration (ms):").grid(row=6, column=0, padx=20, pady=(5, 0), sticky="sw")
        self.duration_slider = ctk.CTkSlider(self.sidebar_frame, from_=50, to=500, number_of_steps=450, variable=self.half_bit_duration)
        self.duration_slider.grid(row=7, column=0, padx=20, pady=(0, 20), sticky="sw")
        self.duration_label = ctk.CTkLabel(self.sidebar_frame, textvariable=self.half_bit_duration)
        self.duration_label.grid(row=8, column=0, padx=20, pady=(0, 20), sticky="sw")
        self.half_bit_duration.trace_add("write", lambda *args: self.duration_label.configure(text=f"{self.half_bit_duration.get()} ms"))
        
    def create_main_content(self):
        self.main_frame = ctk.CTkFrame(self)
        self.main_frame.grid(row=0, column=1, padx=(20, 20), pady=(20, 20), sticky="nsew")
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_rowconfigure(0, weight=1)
        
        # Dictionary to hold the tab frames
        self.tab_frames = {}
        
        self.create_transmit_tab()
        self.create_receive_tab()
        self.create_logs_tab()
        
        self.show_tab('transmit') # Start on the transmit tab

    def create_transmit_tab(self):
        frame = ctk.CTkFrame(self.main_frame)
        self.tab_frames['transmit'] = frame
        frame.grid_columnconfigure(0, weight=1)

        # Title
        ctk.CTkLabel(frame, text="Transmit Data (Screen Flasher)", font=ctk.CTkFont(size=24, weight="bold")).grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")
        
        # Message Input
        ctk.CTkLabel(frame, text="Message:").grid(row=1, column=0, padx=20, pady=(10, 0), sticky="w")
        self.message_input = ctk.CTkTextbox(frame, height=100)
        self.message_input.grid(row=2, column=0, padx=20, pady=(0, 10), sticky="ew")

        # Control Buttons
        self.transmit_button_main = ctk.CTkButton(frame, text="Start Transmission", command=self.start_transmission_thread, fg_color="blue")
        self.transmit_button_main.grid(row=3, column=0, padx=20, pady=10, sticky="ew")
        
        # Progress Bar
        ctk.CTkLabel(frame, text="Progress:").grid(row=4, column=0, padx=20, pady=(10, 0), sticky="w")
        self.transmit_progressbar = ctk.CTkProgressBar(frame, variable=self.transmit_progress)
        self.transmit_progressbar.grid(row=5, column=0, padx=20, pady=(0, 20), sticky="ew")

        # Flash Display (the actual Li-Fi transmitter)
        ctk.CTkLabel(frame, text="Li-Fi Transmitter Display (Point Receiver Camera Here):").grid(row=6, column=0, padx=20, pady=(10, 0), sticky="w")
        self.flash_display = ctk.CTkLabel(frame, text="", height=250, fg_color="black")
        self.flash_display.grid(row=7, column=0, padx=20, pady=(0, 20), sticky="ew")
        
        # Trace the flash_state variable to update the display color
        self.flash_state.trace_add("write", lambda *args: self.flash_display.configure(fg_color=self.flash_state.get()))

    def create_receive_tab(self):
        frame = ctk.CTkFrame(self.main_frame)
        self.tab_frames['receive'] = frame
        frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(frame, text="Receive Data (Camera Demodulator)", font=ctk.CTkFont(size=24, weight="bold")).grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")

        # Control Buttons
        self.receive_start_button = ctk.CTkButton(frame, text="Start Receiving", command=self.start_receive_thread, fg_color="green")
        self.receive_start_button.grid(row=1, column=0, padx=20, pady=(10, 5), sticky="ew")
        
        self.receive_stop_button = ctk.CTkButton(frame, text="Stop Receiving & Process Data", command=self.stop_receiving, fg_color="red")
        self.receive_stop_button.grid(row=2, column=0, padx=20, pady=(5, 10), sticky="ew")
        
        # Camera Feed Display (using a Label as placeholder for OpenCV frame)
        ctk.CTkLabel(frame, text="Camera Feed / Region of Interest (ROI)").grid(row=3, column=0, padx=20, pady=(10, 0), sticky="w")
        self.camera_feed_label = ctk.CTkLabel(frame, text="Camera Disabled", height=300, fg_color="gray20")
        self.camera_feed_label.grid(row=4, column=0, padx=20, pady=(0, 20), sticky="ew")

        # Progress and BER
        progress_frame = ctk.CTkFrame(frame)
        progress_frame.grid(row=5, column=0, padx=20, pady=(0, 20), sticky="ew")
        progress_frame.grid_columnconfigure(0, weight=3)
        progress_frame.grid_columnconfigure(1, weight=1)

        # Progress Bar
        ctk.CTkLabel(progress_frame, text="Reception Progress:").grid(row=0, column=0, padx=10, pady=(5, 0), sticky="w")
        self.receive_progressbar = ctk.CTkProgressBar(progress_frame, variable=self.receive_progress)
        self.receive_progressbar.grid(row=1, column=0, padx=10, pady=(0, 5), sticky="ew")

        # BER Display
        ctk.CTkLabel(progress_frame, text="Bit Error Rate (BER):").grid(row=0, column=1, padx=10, pady=(5, 0), sticky="w")
        self.ber_label = ctk.CTkLabel(progress_frame, textvariable=self.ber)
        self.ber_label.grid(row=1, column=1, padx=10, pady=(0, 5), sticky="w")
        self.ber.trace_add("write", lambda *args: self.ber_label.configure(text=f"{(self.ber.get() * 100):.2f}%"))
        
        # Received Messages Display
        ctk.CTkLabel(frame, text="Received Messages:").grid(row=6, column=0, padx=20, pady=(10, 0), sticky="w")
        self.received_messages_textbox = ctk.CTkTextbox(frame, height=150)
        self.received_messages_textbox.grid(row=7, column=0, padx=20, pady=(0, 20), sticky="ew")
        
    def create_logs_tab(self):
        frame = ctk.CTkFrame(self.main_frame)
        self.tab_frames['logs'] = frame
        frame.grid_columnconfigure(0, weight=1)

        # Title and Export Button
        header_frame = ctk.CTkFrame(frame, fg_color="transparent")
        header_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        header_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(header_frame, text="Transmission Logs", font=ctk.CTkFont(size=24, weight="bold")).grid(row=0, column=0, sticky="w")
        self.export_button = ctk.CTkButton(header_frame, text="Export CSV", command=self.export_logs, width=100)
        self.export_button.grid(row=0, column=1, sticky="e")
        
        # Log Display
        self.logs_textbox = ctk.CTkTextbox(frame, height=500)
        self.logs_textbox.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="nsew")
        frame.grid_rowconfigure(1, weight=1)

    def show_tab(self, tab_name):
        for name, frame in self.tab_frames.items():
            if name == tab_name:
                frame.grid(row=0, column=0, sticky="nsew")
            else:
                frame.grid_forget()
    
    # --- State Management / UI Updates ---
    
    def add_notification(self, msg, type='info'):
        """Simulates the floating notification feature."""
        # For simplicity, we'll print to console and optionally add to a temporary UI element
        print(f"[{type.upper()}] {msg}")
        # In a real CTk app, you'd create a temporary Toplevel window here.
        # This implementation sticks to console for non-critical alerts.

    def add_log(self, type, message, status, ber_value=0.0):
        """Adds a log entry and updates the Logs tab."""
        log = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'type': type,
            'message': message,
            'status': status,
            'ber': f"{ber_value:.4f}"
        }
        self.logs.insert(0, log)
        
        # Update logs textbox (simple version - full table view is complex in CTk)
        self.logs_textbox.delete("1.0", "end")
        for log_entry in self.logs:
            status_color = "green" if log_entry['status'] == 'success' else "red"
            log_line = f"[{log_entry['timestamp']}] {log_entry['type'].upper()} ({log_entry['status'].upper()}) BER: {log_entry['ber']}\n{log_entry['message'][:70]}...\n\n"
            self.logs_textbox.insert("end", log_line)
            # You could add tags here for color coding if needed
            
    def export_logs(self):
        """Exports logs to a CSV file."""
        import csv
        from tkinter.filedialog import asksaveasfilename
        
        filename = asksaveasfilename(defaultextension=".csv",
                                     filetypes=[("CSV files", "*.csv")],
                                     initialfile="lifi_logs.csv")
        if not filename:
            return
        
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as file:
                fieldnames = ['timestamp', 'type', 'status', 'ber', 'message']
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(self.logs)
            self.add_notification(f"Logs exported to {filename}", 'success')
        except Exception as e:
            self.add_notification(f"Error exporting logs: {e}", 'error')

    # --- Transmit Logic ---

    def start_transmission_thread(self):
        if self.is_transmitting: return
        self.is_transmitting = True
        self.transmit_button_main.configure(text="Transmitting...", state="disabled")
        
        # Get message from the textbox
        message_content = self.message_input.get("1.0", "end-1c").strip()
        if not message_content:
            self.add_notification("Please enter a message", 'error')
            self.is_transmitting = False
            self.transmit_button_main.configure(text="Start Transmission", state="normal")
            return
            
        self.transmit_thread = threading.Thread(target=self._run_transmission, args=(message_content,))
        self.transmit_thread.daemon = True
        self.transmit_thread.start()

    def _run_transmission(self, message_content):
        # This runs in a separate thread
        self.add_notification("Starting transmission...", 'info')

        try:
            session_id = floor(random.random() * 100000)
            encrypted = encrypt_payload(message_content, self.use_encryption.get())
            frames = []
            
            # Split into frames
            for i in range(0, len(encrypted), CHUNK_SIZE):
                chunk = encrypted[i:i + CHUNK_SIZE]
                frame = create_frame(chunk, len(frames), session_id, self.use_encryption.get())
                frames.append(frame)

            total_frames = len(frames)
            
            # Use self.after() to schedule the flashing sequence back on the main thread
            self.after(0, self._process_frames_transmission, frames, total_frames, 0)
            
        except Exception as e:
            self.add_notification(f"Transmission error: {e}", 'error')
            self._transmission_cleanup(100, message_content, 'failed')

    def _process_frames_transmission(self, frames, total_frames, current_frame_idx):
        if not self.is_transmitting:
            return

        if current_frame_idx >= total_frames:
            self._transmission_cleanup(100, frames[0][:50] + "...", 'success')
            return

        frame = frames[current_frame_idx]
        binary = string_to_binary(frame)
        encoded = manchester_encode(binary)
        
        # Send Preamble (111100001010) + Data
        full_sequence = manchester_encode(PREAMBLE) + encoded
        
        # Start flashing the sequence
        self.after(0, self._flash_sequence, full_sequence, 0, frames, total_frames, current_frame_idx)

    def _flash_sequence(self, sequence, bit_idx, frames, total_frames, current_frame_idx):
        if not self.is_transmitting:
            return

        if bit_idx >= len(sequence):
            # Finished sending current frame's sequence
            self.flash_state.set('black')
            current_frame_idx += 1
            progress = (current_frame_idx / total_frames) * 100
            self.transmit_progress.set(progress)
            self.add_notification(f"Frame {current_frame_idx}/{total_frames} sent", 'info')
            
            # Move to next frame after a small inter-frame gap (e.g., 5 half-bits)
            inter_frame_gap = self.half_bit_duration.get() * 5
            self.after(inter_frame_gap, self._process_frames_transmission, frames, total_frames, current_frame_idx)
            return

        # Flash the current bit
        bit = sequence[bit_idx]
        color = 'white' if bit == 1 else 'black'
        self.flash_state.set(color)
        
        # Schedule the next bit
        self.after(self.half_bit_duration.get(), self._flash_sequence, sequence, bit_idx + 1, frames, total_frames, current_frame_idx)

    def _transmission_cleanup(self, progress, message, status):
        # Always run on the main thread
        self.is_transmitting = False
        self.transmit_progress.set(progress)
        self.transmit_button_main.configure(text="Start Transmission", state="normal")
        self.flash_state.set('black')
        self.add_notification('Transmission complete' if status == 'success' else 'Transmission failed', status)
        self.add_log('transmit', message, status, 0)

    # --- Receive Logic ---

    def start_receive_thread(self):
        if self.is_receiving: return
        
        self.is_receiving = True
        self.received_bits = []
        self.roi_locked = False
        self.receive_start_button.configure(state="disabled")
        self.receive_stop_button.configure(state="normal")
        self.add_notification("Listening for transmission...", 'info')

        # Start camera setup in a thread
        self.receive_thread = threading.Thread(target=self._setup_camera)
        self.receive_thread.daemon = True
        self.receive_thread.start()

    def _setup_camera(self):
        self.cap = cv2.VideoCapture(0) # 0 for default webcam
        if not self.cap.isOpened():
            self.add_notification("Failed to open camera.", 'error')
            self.after(0, self.stop_receiving) # Cleanup on main thread
            return
            
        # Schedule the main capture loop on the main thread
        self.after(0, self._capture_loop)
        
    def _capture_loop(self):
        if not self.is_receiving or not self.cap: return
        
        current_time_ms = int(time.time() * 1000)
        # Check if enough time has passed based on half_bit_duration
        if current_time_ms - self.last_capture_time >= self.half_bit_duration.get():
            self._capture_and_decode()
            self.last_capture_time = current_time_ms

        # Re-schedule the loop
        self.after(10, self._capture_loop) # Check every 10ms

    def _capture_and_decode(self):
        ret, frame = self.cap.read()
        if not ret: return
        
        h, w, _ = frame.shape
        
        # ROI detection (center 20% of frame)
        roiW, roiH = int(w * 0.2), int(h * 0.2)
        roiX, roiY = int(w * 0.4), int(h * 0.4)
        
        roi = frame[roiY:roiY + roiH, roiX:roiX + roiW]
        
        # Convert ROI to grayscale and calculate average brightness
        gray_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        avg_brightness = np.mean(gray_roi)
        
        threshold = 128
        bit = 1 if avg_brightness > threshold else 0

        self.received_bits.append(bit)
        
        # Check for preamble (simplified check)
        if len(self.received_bits) >= len(PREAMBLE):
            last_preamble = self.received_bits[-len(PREAMBLE):]
            
            # Simple check for the encoded preamble sequence
            target_preamble_bits = [int(b) for b in manchester_encode(PREAMBLE)]
            
            if last_preamble == target_preamble_bits:
                if not self.roi_locked:
                    self.roi_locked = True
                    self.add_notification('Signal locked!', 'success')
        
        # Update progress (rough estimate)
        estimated_total = 5000 
        progress = min((len(self.received_bits) / estimated_total) * 100, 99)
        self.receive_progress.set(progress)
        
        # Update Camera Feed (approximation in CTk: just showing frame count)
        cv2.putText(frame, f"Signal: {'WHITE' if bit == 1 else 'BLACK'} ({avg_brightness:.0f})", 
                    (roiX, roiY - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
        cv2.rectangle(frame, (roiX, roiY), (roiX + roiW, roiY + roiH), 
                      (0, 255, 0) if self.roi_locked else (0, 255, 255), 2)
        
        # To show the actual frame:
        # 1. Convert cv2 image to a format Tkinter can use (e.g., PIL Image)
        # 2. Update the self.camera_feed_label with the new image
        # This is complex in CTk/Tkinter, so for this conversion, we'll skip the real-time feed update 
        # and only rely on the status output.

    def stop_receiving(self):
        if not self.is_receiving: return

        self.is_receiving = False
        self.receive_start_button.configure(state="normal")
        self.receive_stop_button.configure(state="disabled")

        if self.cap:
            self.cap.release()
            self.cap = None
        
        # Schedule the data processing on the main thread
        self.after(0, self._process_received_data)

    def _process_received_data(self):
        # 1. Decode Manchester
        decoded_bits = manchester_decode(self.received_bits)
        
        # 2. Calculate BER
        error_count = decoded_bits.count('?')
        total_bits = len(decoded_bits)
        ber_value = error_count / total_bits if total_bits > 0 else 0
        self.ber.set(ber_value)

        # 3. Convert Binary to String
        clean_decoded = decoded_bits.replace('?', '')
        received_str = binary_to_string(clean_decoded)
        
        # 4. Find Frames
        # Simple regex approximation for PREAMBLE:*:CRC:* structure
        import re
        frame_matches = re.findall(r'PREAMBLE:.*?:CRC:\d+', received_str)
        
        if not frame_matches:
            self.add_notification('No valid frames found', 'error')
            self.add_log('receive', 'No Frames Detected', 'failed', ber_value)
            self.receive_progress.set(0)
            return

        full_message_payload = ''
        success_count = 0

        for frame_str in frame_matches:
            frame_result = parse_frame(frame_str)
            if frame_result['status'] == 'success':
                full_message_payload += frame_result['payload']
                success_count += 1
            else:
                self.add_notification(frame_result['message'], 'error')
        
        if success_count > 0:
            decrypted = decrypt_payload(full_message_payload, self.use_encryption.get())
            
            # Store and display message
            msg_entry = {
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'message': decrypted,
                'ber': ber_value
            }
            self.received_messages.append(msg_entry)
            
            self.received_messages_textbox.insert("end", f"--- {msg_entry['timestamp']} (BER: {(ber_value * 100):.2f}%) ---\n{decrypted}\n\n")
            
            self.add_notification(f"Message received! ({success_count} frames)", 'success')
            self.add_log('receive', decrypted[:50] + '...', 'success', ber_value)
            self.receive_progress.set(100)
        else:
            self.add_notification('All frames corrupted or unrecoverable', 'error')
            self.add_log('receive', 'Corrupted data', 'failed', ber_value)

        self.received_bits = []
        self.roi_locked = False
        self.receive_progress.set(0)

    # --- Cleanup ---
    def on_close(self, event):
        if self.cap:
            self.cap.release()
        cv2.destroyAllWindows()
        if self.transmit_thread and self.transmit_thread.is_alive():
            # You would need a flag in a real app to cleanly stop the thread
            self.is_transmitting = False 
        if self.receive_thread and self.receive_thread.is_alive():
            self.is_receiving = False
        print("Application closed and resources released.")
        self.destroy()

if __name__ == "__main__":
    # Ensure necessary dependencies are installed before running
    # pip install customtkinter opencv-python numpy
    try:
        app = LiFiSystem()
        app.mainloop()
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        sys.exit(1)
