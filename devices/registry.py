import platform, socket, uuid, os
from datetime import datetime

_ID_FILE = os.path.join(os.path.dirname(__file__), "device_id.txt")

def _device_id():
    if os.path.exists(_ID_FILE):
        return open(_ID_FILE).read().strip()
    did = uuid.uuid4().hex
    with open(_ID_FILE, "w") as f:
        f.write(did)
    return did

def snapshot():
    info = {
        "id": _device_id(),
        "name": socket.gethostname(),
        "os": platform.system() + " " + platform.release(),
        "cpu": platform.processor() or platform.machine(),
        "python": platform.python_version(),
        "timestamp": datetime.utcnow().isoformat(),
    }
    try:
        import psutil
        info["cores"] = psutil.cpu_count(logical=True)
        info["cpu_percent"] = psutil.cpu_percent(interval=0.2)
        vm = psutil.virtual_memory()
        info["ram_total_gb"] = round(vm.total / (1024**3), 2)
        info["ram_used_gb"] = round(vm.used / (1024**3), 2)
        try:
            du = psutil.disk_usage("C:\\")
            info["disk_total_gb"] = round(du.total / (1024**3), 2)
            info["disk_free_gb"] = round(du.free / (1024**3), 2)
        except Exception:
            pass
    except ImportError:
        info["psutil"] = "not installed"
    return info
