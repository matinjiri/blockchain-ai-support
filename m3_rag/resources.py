"""Resource monitoring for local, opt-in benchmarks."""
import csv
import platform
import shutil
import subprocess
import threading
from contextlib import contextmanager
from importlib.metadata import version
from time import perf_counter

import psutil


def gpu_snapshot():
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi is None:
        return []
    try:
        command = [nvidia_smi, "--query-gpu=name,memory.used,memory.total,driver_version",
                   "--format=csv,noheader,nounits"]
        output = subprocess.run(command, capture_output=True, text=True, timeout=4, check=True).stdout
        return [{"name": name.strip(), "used_mib": int(used), "total_mib": int(total), "driver": driver.strip()}
                for name, used, total, driver in csv.reader(output.splitlines())]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def resident_snapshot(embedder):
    data = embedder.get("/api/ps")["models"]
    return [{key: entry.get(key) for key in ("name", "digest", "size", "size_vram", "context_length")}
            for entry in data]


def environment(embedder):
    ram = psutil.virtual_memory()
    return {"os": platform.platform(), "architecture": platform.machine(), "python": platform.python_version(),
            "chromadb": version("chromadb"), "psutil": version("psutil"),
            "logical_cpus": psutil.cpu_count(), "physical_cpus": psutil.cpu_count(logical=False),
            "ram_total_bytes": ram.total, "ram_available_bytes": ram.available, "gpu": gpu_snapshot(),
            "ollama": embedder.get("/api/version")["version"],
            "model": {key: embedder.model[key] for key in ("name", "digest", "size", "details")}}


def process_tree(pid):
    try:
        root = psutil.Process(pid)
        return [root, *root.children(recursive=True)]
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return []


def ollama_pid():
    try:
        matches = [conn.pid for conn in psutil.net_connections(kind="tcp")
                   if conn.status == psutil.CONN_LISTEN and conn.laddr.port == 11434
                   and conn.laddr.ip == "127.0.0.1" and conn.pid]
    except (AttributeError, psutil.AccessDenied):
        matches = []
    return matches[0] if matches else None


def rss(processes):
    total = 0
    for process in processes:
        try:
            total += process.memory_info().rss
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return total


@contextmanager
def monitor(period=0.25):
    """Samples include other Ollama children and GPU workloads, if present."""
    app = psutil.Process()
    service_pid = ollama_pid()
    stop = threading.Event()
    started = perf_counter()
    samples = []

    def sample():
        samples.append({"elapsed_seconds": perf_counter() - started,
                        "python_rss_bytes": rss([app]),
                        "ollama_tree_rss_bytes": rss(process_tree(service_pid)) if service_pid else None,
                        "host_available_bytes": psutil.virtual_memory().available,
                        "gpu": gpu_snapshot()})

    def loop():
        while not stop.wait(period):
            sample()

    cpu_start = app.cpu_times()
    sample()
    worker = threading.Thread(target=loop, daemon=True)
    worker.start()
    result = {}
    try:
        yield result
    finally:
        stop.set()
        worker.join()
        sample()
        cpu_end = app.cpu_times()
        result.update({
            "seconds": perf_counter() - started,
            "python_cpu_seconds": (cpu_end.user - cpu_start.user) + (cpu_end.system - cpu_start.system),
            "ollama_listener_pid": service_pid, "nominal_sample_interval_seconds": period,
            "python_peak_rss_bytes": max(row["python_rss_bytes"] for row in samples),
            "ollama_tree_peak_rss_bytes": (max(row["ollama_tree_rss_bytes"] for row in samples)
                                           if service_pid else None),
            "host_min_available_bytes": min(row["host_available_bytes"] for row in samples),
            "gpu_device_peak_used_mib": max((gpu["used_mib"] for row in samples for gpu in row["gpu"]), default=None),
            "samples": samples,
        })
