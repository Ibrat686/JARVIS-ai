"""
jarvis/services/system_service.py
Low-level system information helpers.
"""

from __future__ import annotations

import platform
from datetime import datetime

import psutil

from jarvis.utils.logger import get_logger

log = get_logger(__name__)


def get_system_status() -> dict:
    """Return a dictionary with CPU, RAM, disk, and network stats."""
    cpu = psutil.cpu_percent(interval=1)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    net = psutil.net_io_counters()
    battery = psutil.sensors_battery()

    return {
        "timestamp": datetime.now().isoformat(),
        "platform": platform.platform(),
        "cpu_percent": cpu,
        "cpu_cores": psutil.cpu_count(logical=True),
        "ram_total_mb": ram.total // 1024**2,
        "ram_used_mb": ram.used // 1024**2,
        "ram_percent": ram.percent,
        "disk_total_gb": disk.total // 1024**3,
        "disk_used_gb": disk.used // 1024**3,
        "disk_percent": disk.percent,
        "net_sent_mb": net.bytes_sent // 1024**2,
        "net_recv_mb": net.bytes_recv // 1024**2,
        "battery_percent": battery.percent if battery else None,
        "battery_plugged": battery.power_plugged if battery else None,
    }


def list_processes(top: int = 10) -> list[dict]:
    """Return the top *top* processes sorted by CPU usage."""
    procs = []
    for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
        try:
            procs.append(p.info)
        except psutil.NoSuchProcess:
            pass
    procs.sort(key=lambda x: x.get("cpu_percent", 0) or 0, reverse=True)
    return procs[:top]
