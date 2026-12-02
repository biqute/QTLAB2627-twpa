import serial
from decimal import Decimal, InvalidOperation


def connect_serial(porta="COM1", baudrate=9600, timeout=1):
    return serial.Serial(
        port=porta,
        baudrate=baudrate,
        timeout=timeout
    )
    
# EXAMPLE OF USAGE
"""ser = connect_serial("COM15", baudrate=9600)
try:
    # Esempio: invia un comando terminato da newline
    ser.write(b"comando\n")

    risposta = ser.readline().decode("utf-8", errors="replace").strip()
    print(risposta)
    
    
finally:
    ser.close()"""
    
def set_quicksyn(port, frequency_hz, power_dbm, output_on=False):
    """Set the QuickSyn frequency and power using the native serial commands."""

    try:
        frequency = Decimal(str(frequency_hz))
        power = Decimal(str(power_dbm))
    except InvalidOperation as exc:
        raise ValueError("Frequency and power must be valid numbers.") from exc

    if not frequency.is_finite() or not power.is_finite():
        raise ValueError("Frequency and power must be finite values.")

    # The protocol encodes frequency in millihertz and supports up to 20 GHz.
    frequency_millihz = frequency * 1000
    if frequency <= 0 or frequency > Decimal("20000000000"):
        raise ValueError("Frequency must be positive and no greater than 20 GHz.")
    if frequency_millihz != frequency_millihz.to_integral_value():
        raise ValueError("Frequency resolution is 0.001 Hz.")

    # Power is encoded in tenths of a dBm.
    power_tenths = power * 10
    if power_tenths != power_tenths.to_integral_value():
        raise ValueError("Power resolution is 0.1 dBm.")

    power_int = int(power_tenths)
    if not -32768 <= power_int <= 32767:
        raise ValueError("Power cannot be represented by the command format.")

    frequency_hex = f"{int(frequency_millihz):012X}"
    power_hex = f"{power_int & 0xFFFF:04X}"

    # Control commands are hexadecimal ASCII strings terminated by carriage return.
    commands = [
        "0F00",       # RF output OFF
        "0C" + frequency_hex,  # Set frequency
        "03" + power_hex, # Set power
    ]
    if output_on:
        commands.append("0F01")  # RF output ON

    with serial.Serial(
        port=port,
        baudrate=115200,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        timeout=1,
        xonxoff=False,
        rtscts=False,
        dsrdtr=False,
    ) as ser:
        for command in commands:
            ser.write(command.encode("ascii") + b"\r")
            ser.flush()

    return commands


# EXAMPLE OF USAGE
# set_quicksyn("COM15", 1e8, 10, False)