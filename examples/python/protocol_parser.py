#!/usr/bin/env python3
"""
OpenBikeControl Protocol Parser

Shared module for parsing OpenBikeControl protocol data in both BLE and TCP implementations.
This module provides common functionality for encoding and decoding messages according to
the OpenBikeControl protocol specification.
"""

# Button ID to name mapping (based on PROTOCOL.md)
BUTTON_NAMES = {
    # Gear Shifting (0x01-0x0F)
    0x01: "Shift Up",
    0x02: "Shift Down",
    0x03: "Gear Set",
    0x04: "Chainring Set",
    0x05: "Cassette Set",
    # Navigation (0x10-0x1F)
    0x10: "Up",
    0x11: "Down",
    0x12: "Left/Look Left",
    0x13: "Right/Look Right",
    0x14: "Select/Confirm",
    0x15: "Back/Cancel",
    0x16: "Menu",
    0x17: "Home",
    0x18: "Steer Left",
    0x19: "Steer Right",
    0x1A: "Brake",
    0x1B: "Steering Angle",
    0x1C: "Look Around",
    # Social/Emotes (0x20-0x2F)
    0x20: "Emote",
    0x21: "Push to Talk",
    0x24: "Screenshot",
    # Training Controls (0x30-0x3F)
    0x30: "Increase Difficulty",
    0x31: "Decrease Difficulty",
    0x32: "Skip Interval",
    0x33: "Pause",
    0x34: "Resume",
    0x35: "Lap",
    0x36: "Previous Interval",
    0x37: "U-Turn",
    0x38: "Change Mode",
    0x39: "Take a break",
    0x3A: "Join another rider",
    0x3B: "Change route",
    0x3C: "Cruise Control",
    # View Controls (0x40-0x4F)
    0x40: "Camera View",
    0x44: "HUD Toggle",
    0x45: "Map Toggle",
    0x46: "Spectate rider",
    # Power-ups (0x50-0x5F)
    0x50: "Power-up 1",
    0x51: "Power-up 2",
    0x52: "Power-up 3",
}

# Emote analog values
EMOTE_VALUES = {
    0x00: "No emote",
    0x01: "Pressed (cycle)",
}

# Camera view analog values
CAMERA_VIEW_VALUES = {
    0x00: "No change",
    0x01: "Pressed (cycle)",
}

# Haptic feedback patterns
HAPTIC_PATTERNS = {
    "none": 0x00,
    "short": 0x01,
    "double": 0x02,
    "triple": 0x03,
    "long": 0x04,
    "success": 0x05,
    "warning": 0x06,
    "error": 0x07,
}

# Message types (for TCP/mDNS protocol)
MSG_TYPE_BUTTON_STATE = 0x01
MSG_TYPE_DEVICE_STATUS = 0x02
MSG_TYPE_HAPTIC_FEEDBACK = 0x03
MSG_TYPE_APP_INFO = 0x04
MSG_TYPE_FITNESS_CAPABILITIES = 0x0D
MSG_TYPE_SOURCE_LIFECYCLE = 0x0E
MSG_TYPE_FITNESS_MEASUREMENT = 0x0F

MEASUREMENT_WIDTHS = {0x01: 2, 0x02: 2, 0x03: 2, 0x04: 1}


def parse_button_state(data: bytes) -> list:
    """
    Parse button state data from binary format.
    
    Data format: [Message_Type, Button_ID_1, State_1, Button_ID_2, State_2, ...]
    
    Args:
        data: Raw bytes from BLE notification or TCP message
        
    Returns:
        List of tuples (button_id, state)
    """
    buttons = []
    
    if len(data) == 0:
        return buttons
    
    # Expect message type as first byte
    if data[0] != MSG_TYPE_BUTTON_STATE:
        return buttons
    
    # Parse button state pairs starting after message type
    for i in range(1, len(data), 2):
        if i + 1 < len(data):
            button_id = data[i]
            state = data[i + 1]
            buttons.append((button_id, state))
    
    return buttons


def encode_button_state(buttons: list) -> bytes:
    """
    Encode button state data to binary format.
    
    Args:
        buttons: List of tuples (button_id, state)
        
    Returns:
        Encoded bytes with message type prefix
    """
    data = bytearray()
    data.append(MSG_TYPE_BUTTON_STATE)
    
    for button_id, state in buttons:
        data.append(button_id)
        data.append(state)
    
    return bytes(data)


def encode_steering_angle(angle_deg: float) -> int:
    """
    Encode a calibrated steering angle for button 0x1B.

    Args:
        angle_deg: Angle in degrees, positive = right, negative = left

    Returns:
        State byte (0x02-0xFE), clamped to +/-63 degrees
    """
    value = 0x80 + round(angle_deg * 2)
    return max(0x02, min(0xFE, value))


def decode_steering_angle(state: int):
    """
    Decode a 0x1B state byte to degrees.

    Args:
        state: State byte

    Returns:
        Angle in degrees (positive = right), or None if unavailable/no-op
    """
    if state < 0x02 or state > 0xFE:
        return None
    return (state - 0x80) * 0.5


def encode_look_around(amount: float) -> int:
    """
    Encode a look-around amount for button 0x1C.

    Args:
        amount: -1 (fully left) to +1 (fully right), 0 = straight ahead

    Returns:
        State byte (0x02-0xFE), clamped to +/-1
    """
    value = 0x80 + round(max(-1.0, min(1.0, amount)) * 126)
    return max(0x02, min(0xFE, value))


def decode_look_around(state: int):
    """
    Decode a 0x1C state byte.

    Args:
        state: State byte

    Returns:
        Amount from -1 (left) to +1 (right), 0.0 when not looking, or None for a no-op
    """
    if state == 0x00:
        return 0.0
    if state < 0x02 or state > 0xFE:
        return None
    return (state - 0x80) / 126


def format_button_state(button_id: int, state: int) -> str:
    """
    Format button state for display.
    
    Args:
        button_id: Button identifier
        state: Button state (0=released, 1=pressed, 2-255=analog)
        
    Returns:
        Formatted string
    """
    button_name = BUTTON_NAMES.get(button_id, f"Button 0x{button_id:02X}")

    # Special handling for gear selection buttons (0x03-0x05): direct 1-based index, not a percentage
    if button_id in (0x03, 0x04, 0x05):
        if state == 0:
            return f"{button_name}: RELEASED"
        if state == 1:
            return f"{button_name}: NO-OP (reserved)"
        return f"{button_name}: GEAR {state - 1}"

    # Special handling for Brake button (0x1A): value - 1 = percent, up to 200% for two levers
    if button_id == 0x1A:
        if state == 0:
            return f"{button_name}: RELEASED"
        if state == 1:
            return f"{button_name}: FULL (100%)"
        return f"{button_name}: {min(state - 1, 200)}%"

    # Special handling for Steering Angle (0x1B): signed 0.5 degree steps centered on 0x80
    if button_id == 0x1B:
        if state == 0:
            return f"{button_name}: UNAVAILABLE"
        if state == 1 or state == 0xFF:
            return f"{button_name}: NO-OP (reserved 0x{state:02X})"
        angle = decode_steering_angle(state)
        if angle == 0:
            return f"{button_name}: CENTER (0.0°)"
        direction = "RIGHT" if angle > 0 else "LEFT"
        return f"{button_name}: {direction} {abs(angle):.1f}°"

    # Special handling for Look Around (0x1C): signed share of the app's look range centered on 0x80
    if button_id == 0x1C:
        if state == 0:
            return f"{button_name}: RELEASED"
        if state == 1 or state == 0xFF:
            return f"{button_name}: NO-OP (reserved 0x{state:02X})"
        amount = decode_look_around(state)
        if amount == 0:
            return f"{button_name}: CENTER"
        direction = "RIGHT" if amount > 0 else "LEFT"
        return f"{button_name}: {direction} {abs(amount) * 100:.0f}%"

    # Special handling for Cruise Control button (0x3C): value x 5 watts, not a percentage
    if button_id == 0x3C:
        if state == 0:
            return f"{button_name}: RELEASED"
        if state == 1:
            return f"{button_name}: PRESSED (engage at current power)"
        if state <= 0x09:
            return f"{button_name}: NO-OP (reserved 0x{state:02X})"
        return f"{button_name}: TARGET {state * 5} W"

    # Special handling for Emote button (0x20)
    if button_id == 0x20:
        if state in EMOTE_VALUES:
            emote_name = EMOTE_VALUES[state]
        elif 0x02 <= state <= 0x1F:
            emote_name = f"App-specific emote (0x{state:02X})"
        else:
            emote_name = f"Unknown emote (0x{state:02X})"
        return f"{button_name}: {emote_name}"
    
    # Special handling for Camera View button (0x40)
    if button_id == 0x40:
        if state in CAMERA_VIEW_VALUES:
            camera_name = CAMERA_VIEW_VALUES[state]
        elif 0x02 <= state <= 0x1F:
            camera_name = f"App-specific camera view (0x{state:02X})"
        else:
            camera_name = f"Unknown camera (0x{state:02X})"
        return f"{button_name}: {camera_name}"
    
    # Standard button state handling
    if state == 0:
        state_str = "RELEASED"
    elif state == 1:
        state_str = "PRESSED"
    else:
        # Analog value (2-255)
        percentage = int((state - 2) / (255 - 2) * 100)
        state_str = f"ANALOG {percentage}%"
    
    return f"{button_name}: {state_str}"


def parse_device_status(data: bytes) -> dict:
    """
    Parse device status message from binary format.
    
    Data format: [Message_Type, Battery, Connected]
    
    Args:
        data: Raw bytes from TCP message
        
    Returns:
        Dictionary with battery and connected status
    """
    if len(data) < 3:
        raise ValueError("Device status message too short")
    
    if data[0] != MSG_TYPE_DEVICE_STATUS:
        raise ValueError(f"Invalid message type: {data[0]}, expected {MSG_TYPE_DEVICE_STATUS}")
    
    battery = data[1] if data[1] != 0xFF else None
    connected = data[2] == 0x01
    
    return {
        "battery": battery,
        "connected": connected
    }


def encode_device_status(battery: int = None, connected: bool = True) -> bytes:
    """
    Encode device status message to binary format.
    
    Args:
        battery: Battery level 0-100, or None if not applicable
        connected: Connection state
        
    Returns:
        Encoded bytes
    """
    battery_byte = 0xFF if battery is None else battery
    connected_byte = 0x01 if connected else 0x00
    
    return bytes([MSG_TYPE_DEVICE_STATUS, battery_byte, connected_byte])


def encode_haptic_feedback(pattern: str = "short", duration: int = 0, 
                          intensity: int = 0) -> bytes:
    """
    Encode haptic feedback command to binary format.
    
    Args:
        pattern: Haptic pattern name (see HAPTIC_PATTERNS)
        duration: Duration in 10ms units (0 = use default)
        intensity: Intensity 0-255 (0 = use default)
        
    Returns:
        Encoded bytes with message type prefix
    """
    pattern_byte = HAPTIC_PATTERNS.get(pattern, HAPTIC_PATTERNS["short"])
    
    data = bytearray()
    data.append(MSG_TYPE_HAPTIC_FEEDBACK)
    data.extend([pattern_byte, duration, intensity])
    
    return bytes(data)


def parse_haptic_feedback(data: bytes) -> dict:
    """
    Parse haptic feedback command from binary format.
    
    Data format: [Message_Type, Pattern, Duration, Intensity]
    
    Args:
        data: Raw bytes
        
    Returns:
        Dictionary with pattern, duration, and intensity
    """
    if len(data) < 4:
        raise ValueError("Haptic feedback message too short")
    
    if data[0] != MSG_TYPE_HAPTIC_FEEDBACK:
        raise ValueError(f"Invalid message type: {data[0]}")
    
    pattern_byte = data[1]
    duration = data[2]
    intensity = data[3]
    
    # Reverse lookup pattern name
    pattern_name = "unknown"
    for name, value in HAPTIC_PATTERNS.items():
        if value == pattern_byte:
            pattern_name = name
            break
    
    return {
        "pattern": pattern_name,
        "pattern_byte": pattern_byte,
        "duration": duration,
        "intensity": intensity
    }


def encode_app_info(app_id: str = "example-app", app_version: str = "1.0.0",
                   supported_buttons: list = None) -> bytes:
    """
    Encode app information to binary format.
    
    Args:
        app_id: App identifier string
        app_version: App version string
        supported_buttons: List of supported button IDs (empty list = all buttons)
        
    Returns:
        Encoded bytes with message type prefix
    """
    if supported_buttons is None:
        supported_buttons = []
    
    app_id_bytes = app_id.encode('utf-8')[:32]  # Max 32 chars
    app_version_bytes = app_version.encode('utf-8')[:32]  # Max 32 chars
    
    data = bytearray()
    data.append(MSG_TYPE_APP_INFO)
    data.append(0x01)  # Version
    data.append(len(app_id_bytes))  # App ID length
    data.extend(app_id_bytes)  # App ID
    data.append(len(app_version_bytes))  # App Version length
    data.extend(app_version_bytes)  # App Version
    data.append(len(supported_buttons))  # Button count
    data.extend(supported_buttons)  # Button IDs
    
    return bytes(data)


def parse_app_info(data: bytes) -> dict:
    """
    Parse app information from binary format.
    
    Data format: [Message_Type, Version, App_ID_Length, App_ID..., ...]
    
    Args:
        data: Raw bytes
        
    Returns:
        Dictionary with app_id, app_version, and supported_buttons
    """
    if len(data) < 1 or data[0] != MSG_TYPE_APP_INFO:
        raise ValueError("Invalid message type")
    
    idx = 1  # Start after message type
    
    if len(data) < idx + 3:
        raise ValueError("App info message too short")
    
    version = data[idx]
    idx += 1
    
    if version != 0x01:
        raise ValueError(f"Unsupported app info version: {version}")
    
    # Parse App ID with bounds checking
    if idx >= len(data):
        raise ValueError("Missing app ID length")
    app_id_len = data[idx]
    idx += 1
    if idx + app_id_len > len(data):
        raise ValueError("App ID length exceeds buffer")
    app_id = bytes(data[idx:idx+app_id_len]).decode('utf-8')
    idx += app_id_len

    # Parse App Version with bounds checking
    if idx >= len(data):
        raise ValueError("Missing app version length")
    app_version_len = data[idx]
    idx += 1
    if idx + app_version_len > len(data):
        raise ValueError("App version length exceeds buffer")
    app_version = bytes(data[idx:idx+app_version_len]).decode('utf-8')
    idx += app_version_len

    # Parse Button IDs with bounds checking
    if idx >= len(data):
        raise ValueError("Missing button count")
    button_count = data[idx]
    idx += 1
    if idx + button_count > len(data):
        raise ValueError("Button count exceeds buffer")
    button_ids = list(data[idx:idx+button_count])
    
    return {
        "app_id": app_id,
        "app_version": app_version,
        "supported_buttons": button_ids
    }


def encode_fitness_capabilities(sources: list) -> bytes:
    """Encode sources as ``[(source_id, source_type, [measurement_ids])]``."""
    if len(sources) > 255:
        raise ValueError("too many fitness data sources")
    data = bytearray([MSG_TYPE_FITNESS_CAPABILITIES, 0x01, len(sources)])
    for source_id, source_type, measurements in sources:
        if not 0 <= source_id <= 255 or not 0 <= source_type <= 255:
            raise ValueError("source fields must fit in one byte")
        if len(measurements) > 255:
            raise ValueError("too many measurements for source")
        data.extend([source_id, source_type, len(measurements), *measurements])
    return bytes(data)


def parse_fitness_capabilities(data: bytes) -> list:
    if len(data) < 3 or data[0] != MSG_TYPE_FITNESS_CAPABILITIES or data[1] != 0x01:
        raise ValueError("invalid fitness capabilities message")
    idx, sources = 3, []
    for _ in range(data[2]):
        if idx + 3 > len(data):
            raise ValueError("truncated fitness source")
        source_id, source_type, count = data[idx:idx + 3]
        idx += 3
        if idx + count > len(data):
            raise ValueError("truncated source measurements")
        sources.append((source_id, source_type, list(data[idx:idx + count])))
        idx += count
    if idx != len(data):
        raise ValueError("trailing bytes in fitness capabilities message")
    return sources


def encode_source_lifecycle(source_id: int, state: int) -> bytes:
    if not 0 <= source_id <= 255 or state not in (1, 2, 3):
        raise ValueError("invalid source lifecycle")
    return bytes([MSG_TYPE_SOURCE_LIFECYCLE, source_id, state])


def parse_source_lifecycle(data: bytes) -> dict:
    if len(data) != 3 or data[0] != MSG_TYPE_SOURCE_LIFECYCLE or data[2] not in (1, 2, 3):
        raise ValueError("invalid source lifecycle message")
    return {"source_id": data[1], "state": data[2]}


def encode_fitness_measurement(source_id: int, measurement_id: int, flags: int,
                               sequence: int, value: int) -> bytes:
    width = MEASUREMENT_WIDTHS.get(measurement_id)
    if width is None or not all(0 <= x <= 255 for x in (source_id, flags, sequence)):
        raise ValueError("invalid fitness measurement fields")
    if not 0 <= value < 1 << (8 * width):
        raise ValueError("measurement value does not fit its encoding")
    return bytes([MSG_TYPE_FITNESS_MEASUREMENT, source_id, measurement_id,
                  flags, sequence]) + value.to_bytes(width, "little")


def parse_fitness_measurement(data: bytes) -> dict:
    if len(data) < 6 or data[0] != MSG_TYPE_FITNESS_MEASUREMENT:
        raise ValueError("invalid fitness measurement message")
    source_id, measurement_id, flags, sequence = data[1:5]
    width = MEASUREMENT_WIDTHS.get(measurement_id)
    if width is None or len(data) != 5 + width:
        raise ValueError("invalid fitness measurement payload")
    return {"source_id": source_id, "measurement_id": measurement_id,
            "flags": flags, "sequence": sequence,
            "value": int.from_bytes(data[5:], "little")}
