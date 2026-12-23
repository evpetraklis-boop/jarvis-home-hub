import os
import sys
import time
from datetime import datetime

BASE_DIR = r"C:\Jarvis_System"
CORE_DIR = os.path.join(BASE_DIR, "core")
if CORE_DIR not in sys.path:
    sys.path.insert(0, CORE_DIR)

import memory_engine as mem_eng


def tick(memory):
    pending = [f for f in memory.get("facts", []) if f.get("status") == "needs_review"]
    archived_count = mem_eng.archive_old_superseded(memory, keep_latest_n=5)
    stamp = datetime.now().strftime("%H:%M:%S")
    msg = f"[{stamp}] Jarvis aktiv | Offene Freigaben: {len(pending)}"
    if archived_count > 0:
        msg += f" | Archiviert: {archived_count}"
    print(msg)


def main(interval_seconds=60):
    print("Starte Jarvis Hintergrund-Runner...")
    print("Beenden mit Strg + C im Fenster.")
    while True:
        try:
            memory = mem_eng.load_memory()
            tick(memory)
        except Exception as err:
            print(f"[Fehler im Lauf] {err}")
        time.sleep(interval_seconds)


if __name__ == "__main__":
    main(interval_seconds=60)