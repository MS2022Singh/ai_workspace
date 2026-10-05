from pathlib import Path

p = Path("core/events/bus.py")
src = p.read_text(encoding="utf-8")

if "event_bus = EventBus()" not in src:
    if "class EventBus" not in src:
        # Entire file is broken — rewrite from scratch
        src = '''import time
from pubsub import pub

class EventBus:
    def __init__(self):
        self.state = "IDLE"
        self.logs = []
        self.log("EventBus initialized. State: IDLE")

    def set_state(self, new_state: str):
        self.state = new_state
        self.log(f"OS State Transition -> [{self.state}]")
        try:
            pub.sendMessage("os_state_change", state=self.state)
        except Exception:
            pass

    def log(self, message: str, level: str = "INFO"):
        timestamp = time.strftime("%H:%M:%S")
        entry = f"[{timestamp}] [{level}] {message}"
        self.logs.append(entry)
        if len(self.logs) > 500:
            self.logs.pop(0)

    def get_logs(self):
        return list(self.logs)

# Module-level singleton — this is what other modules import
event_bus = EventBus()
'''
        print("REBUILT: core/events/bus.py from scratch")
    else:
        # Class exists, just missing the singleton
        src = src.rstrip() + "\n\n# Module-level singleton\nevent_bus = EventBus()\n"
        print("APPENDED: event_bus = EventBus()")
    p.write_text(src, encoding="utf-8")
else:
    print("SKIP: event_bus already exported")

# Clear stale bytecode cache
import shutil, os
cache = Path("core/events/__pycache__")
if cache.exists():
    shutil.rmtree(cache, ignore_errors=True)
    print("Cleared: core/events/__pycache__")
