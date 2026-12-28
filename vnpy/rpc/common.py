"""
Heartbeat settings and interrupt handling for RPC.
"""

import signal
import threading


# Achieve Ctrl-c interrupt recv
if threading.current_thread() is threading.main_thread():
    signal.signal(signal.SIGINT, signal.SIG_DFL)


HEARTBEAT_TOPIC: str = "heartbeat"
HEARTBEAT_INTERVAL: int = 10
HEARTBEAT_TOLERANCE: int = 30
