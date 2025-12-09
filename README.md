📡 Li-Fi Communication System – Full Documentation

A complete Python-based optical data transmission and reception system using screen flashes and camera decoding.

🔥 Overview

This project implements a Li-Fi communication system:
you transmit data using light pulses from the screen, and a receiver camera decodes the incoming flashes into binary data, verifies it, decrypts it, and presents the message.

This README explains:

How optical data encoding works

Manchester encoding

CRC32 validation

XOR encryption

Frame structure

Region-of-interest (ROI) sampling

GUI design

DTMF (Dual Tone Multi-Frequency) concepts

End-to-end transmission pipeline

Troubleshooting

Requirements and setup

Everything is described both conceptually and technically.

🧠 1. What is Li-Fi?

Li-Fi is a communication method that uses light instead of radio waves (Wi-Fi). In this implementation:

The transmitter screen rapidly changes brightness (flashes white/black) to encode bits.

The receiver camera captures these brightness changes frame-by-frame.

Data is reconstructed from the brightness pattern.

This is a low-bandwidth, short-range Li-Fi implementation, designed for reliability and visual debugging.

🔢 2. Digital Signaling Concepts
2.1 Why not just blink LED = 1, dark = 0?

Because:

Cameras have exposure adjustments

Light flicker can be uneven

Frame rate mismatch causes errors

Ambient light interferes

So we use a self-clocking encoding method (Manchester).

🔁 3. Manchester Encoding (Used in Your System)

Manchester encoding solves synchronization problems:

Bit	Manchester Output
0	10
1	01

Every bit becomes a transition, guaranteeing timing info.

Why we use Manchester:

✔ Auto-synchronizing
✔ Resistant to brightness inconsistencies
✔ Camera-friendly
✔ Easy to threshold into bright/dark regions

🧰 4. XOR Encryption (Simple Symmetric Masking)

Your system includes a basic XOR cipher:

encrypted_byte = original_byte ^ key


Properties:

Not secure for cryptography

Prevents raw readability of transmitted frames

Lightweight and reversible

Useful for simple privacy or demonstration

🛡️ 5. CRC32 – Error Detection

Every frame carries a CRC32 checksum.

How it works:

Sender computes CRC32 over data.

Sender attaches the CRC32 value.

Receiver recalculates CRC32.

If they match → frame is valid.

If they differ → the frame had errors (camera noise, glare, misread ROI).

CRC is essential for optical communication where noise is unpredictable.

📦 6. Frame Structure

Each transmission frame has:

Field	Purpose
Preamble	Helps the receiver detect the start and synchronize intensity levels
Header	Contains metadata: payload length, encoding format
Payload	XOR-encrypted message bytes
CRC32	For data integrity

This helps the system reconstruct entire messages reliably.

🎥 7. Camera ROI (Region of Interest) Sampling

Instead of analyzing the full camera frame, we sample a small ROI:

ROI = center or user-defined rectangle


Why?

Faster processing

Less susceptible to ambient noise

Higher accuracy

Less exposure variation

We compute average brightness of the ROI → that becomes the signal.

🎛️ 8. GUI Overview (CustomTkinter)

Your system includes a full GUI with:

Transmitter

Input text box

Encoding options

Encryption key

Frame preview

Transmission flash window

Logging panel

Receiver

Camera feed preview

Real-time brightness graph

Real-time Manchester decoded bits

CRC validation output

Detected payload

Save logs

Additional Features

Threaded camera reading

Safe shutdown

BER (Bit Error Rate) tracking

Adaptive timing for slow cameras

🔊 9. DTMF (Dual Tone Multi-Frequency) – Full Explanation

Even though your system uses light, we include this section to explain DTMF due to your request.

9.1 What is DTMF?

DTMF is a signaling method used in telecommunication (telephone keypads).
Each keypress generates two audio tones simultaneously:

One tone from the low-frequency group

One tone from the high-frequency group

Example:

Key	Low Freq	High Freq
5	770 Hz	1336 Hz

When you press “5”, the phone sends 770 Hz + 1336 Hz mixed together.

9.2 Why Two Tones?

Because:

Single frequency could be confused with ambient signals

Two-tone combination is unique

Telephony systems can reliably detect it

DTMF is resilient, simple, and widely used.

9.3 DTMF vs Li-Fi
Feature	DTMF	Li-Fi
Medium	Sound	Light
Bandwidth	Low	Higher (screens/cameras are faster)
Interference	Noise-sensitive	Light-sensitive
Encoding	Frequency pairs	Brightness transitions
Tolerance	High	Medium

DTMF is audio-based signaling, but the concept of modulating a signal to represent data is shared with Li-Fi.

🛠️ 10. Transmission Pipeline (Step-By-Step)
Sender Side

User enters data

Data → bytes

XOR-encrypted

CRC32 appended

Manchester encoded

Converted to a flash-timing schedule

Full-screen window flashes white/black

Camera observes flashes

Receiver Side

Camera captures frames

ROI average brightness measured

Threshold → bright/dark

Decode Manchester transitions

Recover original bits

Extract payload

Verify CRC32

XOR-decrypt payload

Display final message

🧩 11. End-to-End Example

Message:

HELLO


Processing:

HELLO
→ ASCII bytes
→ XOR encryption
→ Manchester encoding
→ Flash sequence
→ Camera captures
→ Decode
→ Reconstruct bits
→ Decrypt
→ CRC verified
→ Output = HELLO

⚙️ 12. Installation & Requirements
Install dependencies:
pip install opencv-python
pip install customtkinter
pip install numpy
pip install pillow

🧪 13. Calibration Tips
To improve detection:

Screen brightness at 100%

Camera exposure locked if possible

ROI should be centered and stable

Avoid mixed lighting (e.g., fluorescent flicker)

🚨 14. Troubleshooting
Issue	Cause	Fix
CRC fails	Camera noise	Increase ROI size
Flicker unstable	Auto-exposure	Lock exposure
Brightness flat	Wrong threshold	Recalibrate in receiver
Slow decode	30 FPS camera	Reduce bit timing
🏁 Final Notes

This is a fully functional demonstration of optical free-space communication using simple hardware:

Any laptop screen → transmitter

Any webcam → receiver

With encoding, encryption, CRC protection, and a full GUI, this project is an excellent demonstration of:

✔ digital communications
✔ error checking
✔ optical signaling
✔ GUI engineering
✔ real-time data processing
