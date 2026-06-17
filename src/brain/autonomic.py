import threading
import json
import schedule
import os
import sys
import time
from config import REFLEXES_FILE
from src.skin.terminal import Colors
from src.system.emitter import EventBus

def save_reflex_to_disk(task_id, frequency, time_str):
    """Updates the reflexes.json 'DNA' file."""
    reflexes = []
    if os.path.exists(REFLEXES_FILE):
        with open(REFLEXES_FILE, "r") as f:
            reflexes = json.load(f)

    # Filter out old version of same task
    reflexes = [r for r in reflexes if r['task_id'] != task_id]
    reflexes.append({"task_id": task_id, "frequency": frequency, "time_str": time_str})

    with open(REFLEXES_FILE, "w") as f:
        json.dump(reflexes, f, indent=2)

def load_and_register_reflex():
    if not os.path.exists(REFLEXES_FILE):
        # Create the directory if it doesn't exist
        os.makedirs(os.path.dirname(REFLEXES_FILE), exist_ok=True)
        # Seed with a default reflex
        save_reflex_to_disk("morning_reflex", "daily", "07:30")
        return load_and_register_reflex()

    with open(REFLEXES_FILE, "r") as f:
        reflexes = json.load(f)
        for r in reflexes:
            schedule_reflex(r['task_id'], r['frequency'], r['time_str'])

def print_schedule_dashboard():
    jobs = schedule.get_jobs()

    # Start building the string instead of printing directly
    lines = []
    lines.append(f"\n{Colors.BOLD}{Colors.OKBLUE}📋 Astra Autonomic Dashboard{Colors.ENDC}")
    lines.append(f"{Colors.OKCYAN}{'='*55}{Colors.ENDC}")

    if not jobs:
        lines.append(f"  {Colors.WARNING}No active reflexes in the spinal cord.{Colors.ENDC}")
    else:
        for job in jobs:
            next_run = job.next_run.strftime("%H:%M (%b %d)")
            task_id = job.job_func.keywords.get('task_id', 'Unknown Reflex')
            task_display = f"{Colors.BOLD}{task_id:<20}{Colors.ENDC}"
            lines.append(f"  🕒 {next_run}  -->  🧬 {task_display}")

    lines.append(f"{Colors.OKCYAN}{'='*55}{Colors.ENDC}\n")

    # 1. Join it all together
    full_dashboard = "\n".join(lines)

    # 2. Print it for YOU (the terminal)
    print(full_dashboard)

    # 3. Return it for ASTRA (the tool result)
    return full_dashboard


def initialize_ans():
    """
    Explicitly starts the heartbeat.
    Call this from app.py ONLY when the brain is ready.
    """
    from src.skin.terminal import Colors

    os.makedirs(os.path.dirname(REFLEXES_FILE), exist_ok=True)
    print(f"\n{Colors.OKBLUE}🧬 [ANS] Initializing Autonomic Nervous System...{Colors.ENDC}")
    load_and_register_reflex()

    def scheduler_loop():
        while True:
            schedule.run_pending()
            time.sleep(60)

    # Start the thread
    thread = threading.Thread(target=scheduler_loop, daemon=True)
    thread.start()
    print(f"🧬 ANS: {len(schedule.get_jobs())} reflexes online.")
    print(f"{Colors.OKGREEN}✅ [ANS] Heartbeat active in background.{Colors.ENDC}")

def schedule_reflex(task_id, frequency, time_str):
    if frequency == "daily":
        schedule.every().day.at(time_str).do(fire_reflex, task_id=task_id)
    print(f"  🧬 Registered Reflex: {task_id} at {time_str} {frequency}")

def fire_reflex(task_id):
    """
    Dynamically finds a function by its string name within this module.
    """
    # sys.modules[__name__] refers to this current file (brain/autonomic.py)
    reflex_func = getattr(sys.modules[__name__], task_id, None)

    if reflex_func:
        # Execute the function
        reflex_func()
    else:
        EventBus.emit_error(f"⚠️ Reflex '{task_id}' not found in autonomic lobe.")

# --- The Reflexes (The actual functions) ---
# Name these exactly what you put in the 'task_id' of the reflexes JSON.
def morning_reflex():
    """Demo reflex: fires daily to show how the autonomic/cron loop works."""
    from src.brain.agents import run_agent_turn, AGENTS
    response = run_agent_turn(
        "cron:morning",
        "Good morning! Give the user a short, warm good-morning greeting and one "
        "encouraging line for the day. Keep it brief.",
        AGENTS["main"],
    )
    EventBus.emit(response, channel="content")
