import socket
import uuid
from datetime import datetime
import hashlib
import time

def get_hostname():
    return socket.gethostname()

def get_device_id():
    return hex(uuid.getnode())

def get_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def get_date():
    return datetime.now().strftime("%Y-%m-%d")

def bytes_to_gb(bytes_value):
    return round(bytes_value / (1024**3), 2)

def clean_dict(data):
    return {k: v for k, v in data.items() if v is not None}

def dict_changed(old, new):
    return old != new

def normalize_string(value):
    return value.strip().lower() if isinstance(value, str) else value

def generate_device_hash(data: str):
    return hashlib.sha256(data.encode()).hexdigest()[:16]

def retry(func, retries=3, delay=1):
    for _ in range(retries):
        try:
            return func()
        except Exception:
            time.sleep(delay)
    return None
    
def format_runtime(start_time_str):
    if not start_time_str:
        return "N/A", 0

    try:
        start_time = datetime.fromisoformat(start_time_str)
        delta = datetime.now() - start_time
        seconds = int(delta.total_seconds())

        hrs = seconds // 3600
        mins = (seconds % 3600) // 60
        secs = seconds % 60

        return f"{hrs:02d}:{mins:02d}:{secs:02d}", seconds
    except Exception:
        return "N/A", 0
    
