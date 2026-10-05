import time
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
