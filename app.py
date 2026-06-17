#!/usr/bin/env python3
# mini-openclaw.py - A minimal OpenClaw clone

import json
import os
import time
from datetime import datetime
import threading

from src.brain.autonomic import initialize_ans
from config import SESSIONS_DIR, MEMORY_DIR, WORKSPACE
from src.skin.terminal import AstraTUI
# ─── REPL ───

def main():
    for d in [WORKSPACE, SESSIONS_DIR, MEMORY_DIR]:
        os.makedirs(d, exist_ok=True)

    initialize_ans()
    app = AstraTUI()
    app.run()



if __name__ == "__main__":
    main()
