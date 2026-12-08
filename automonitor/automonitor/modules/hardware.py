import platform
import psutil
import logging
import shutil

logger = logging.getLogger(__name__)

def get_hardware_info():
    try:
        return {
            "arquitectura": platform.machine(),
            "cpu_model": platform.processor(),
            "cpu_cores": psutil.cpu_count(),
            "cpu_freq_mhz": psutil.cpu_freq().current if psutil.cpu_freq() else None,
            "ram_total_gb": round(psutil.virtual_memory().total / (1024**3), 2),
            "disk_total_gb": round(psutil.disk_usage('/').total / (1024**3), 2)
        }
    except Exception as e:
        logger.error(f"Error hardware: {e}")
        return {}
    
def get_disk_usage():
    total, usado, libre = shutil.disk_usage("/")
    gb = 1024 ** 3
    return {
        "total": round(total / gb, 2),
        "usado": round(usado / gb, 2),
        "libre": round(libre / gb, 2)
    }

def get_usage(pid):
    try:
        if pid is None:
            return "N/A", "N/A"

        p = psutil.Process(int(pid))
        cpu = p.cpu_percent(interval=0.1)
        mem = p.memory_info().rss / (1024 * 1024)  # MB

        return f"{cpu:.1f}%", f"{mem:.1f}MB"

    except Exception:
        return "N/A", "N/A"