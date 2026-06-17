from datetime import datetime
import os
import json
import subprocess
from config import APPROVALS_FILE, WORKSPACE
from src.system.logger import logger
from src.brain.autonomic import save_reflex_to_disk, print_schedule_dashboard, schedule_reflex
from src.skills.habits import log_habit
from src.skills.agenda import get_calendar_events
from src.skills.selfcare import toggle_debug
# ─── Permission Controls ───

SAFE_COMMANDS = {"ls", "cat", "head", "tail", "wc", "date", "whoami",
                 "echo", "pwd", "which", "git", "python", "node", "npm"}

COMPLEX_TOOLS = ["read_file", "write_file", "terminal_run", "search_repo"]
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "Run a shell command",
            "parameters": {
                "type": "object",
                "properties": {"command": {"type": "string"}},
                "required": ["command"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a file from the filesystem",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write content to a file",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"}
                },
                "required": ["path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "view_schedule",
            "description": "Use this whenever the user asks 'what is scheduled', 'show my tasks', 'what's the current routine', or asks about upcoming autonomic reflexes. Returns the live schedule from the system."
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_scheduled_task",
            "description": "Schedule a recurring task. Currently available reflex: morning_reflex.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "string"},
                    "time_str": {"type": "string", "description": "Format HH:MM (24h)"},
                    "frequency": {"type": "string", "enum": ["daily"]}
                },
                "required": ["task_id", "time_str", "frequency"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "Get the current time, day of the week, and date. Use this to orient yourself before scheduling tasks or checking deadlines.",
            "parameters": {
                "type": "object",
                "properties": {}, # No input needed from the LLM
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "log_habit",
            "description": "Updates the daily status for a specific habit in the habits.json file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "habit_id": {
                        "type": "string",
                        "enum": ["gym", "stretching", "meditation"],
                        "description": "The unique key for the habit as defined in habits.json."
                    },
                    "status": {
                        "type": "string",
                        "enum": ["yes", "no", "skip"],
                        "description": "The completion status: 'yes' (did it), 'no' (missed it), or 'skip' (planned rest day/skip)."
                    },
                    "date": {
                        "type": "string",
                        "description": "The date in YYYY-MM-DD format. Defaults to today."
                    }
                },
                "required": ["habit_id", "status"]
            }
        }
    },
    {
        "type": "function",
        "function":  {
            "name": "get_calendar_events",
            "description": "Fetches calendar events from the Google Calendar iCal secret URL based on a natural language time period. Supports natural language like 'tomorrow', 'next Friday', 'overdue', or 'March 1st'.' ",
            "parameters": {
                "type": "object",
                "properties": {
                    "natural_query": {
                        "type": "string",
                        "description": "The time or timeframe to check (e.g., 'today', 'tomorrow', 'this week'). Defaults to 'today'.",
                        "default": "today"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "toggle_debug",
            "description": "Enables or disables verbose system debug logs in the terminal. Call this if the user asks to 'turn on debug' or 'turn off debug'.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {"type": "boolean"}
                },
                "required": ["status"]
            }
        }
    }
]

def execute_tool(name, tool_input):
    if name == "run_command":
        cmd = tool_input["command"]
        safety = check_command_safety(cmd)
        if safety == "needs_approval":
            print(f"\n  ⚠️  Command: {cmd}")
            confirm = input("  Allow? (y/n): ").strip().lower()
            if confirm != "y":
                save_approval(cmd, False)
                return "Permission denied by user."
            save_approval(cmd, True)
        try:
            result = subprocess.run(
                cmd, shell=True, capture_output=True, text=True, timeout=30
            )
            output = result.stdout + result.stderr
            return output if output else "(no output)"
        except subprocess.TimeoutExpired:
            return "Command timed out after 30 seconds"
        except Exception as e:
            return f"Error: {e}"

    elif name == "read_file":
        path = tool_input["path"]

        # 1. Try exactly what the model asked for
        # 2. Try prepending the WORKSPACE path (The Fix)
        # 3. Try prepending the current working directory
        possible_paths = [
            path,
            os.path.join(WORKSPACE, path),
            os.path.join(os.getcwd(), path)
        ]
        for p in possible_paths:
            full_path = os.path.expanduser(p)
            if os.path.exists(full_path) and os.path.isfile(full_path):
                try:
                    with open(full_path, "r") as f:
                        return f.read()[:10000]
                except Exception as e:
                    return f"Error reading {full_path}: {e}"

        # If all fail, tell the model exactly where we looked so it can correct itself
        return f"Error: File '{path}' not found. Checked: {possible_paths}"

    elif name == "write_file":
        try:
            os.makedirs(os.path.dirname(tool_input["path"]) or ".", exist_ok=True)
            with open(tool_input["path"], "w") as f:
                f.write(tool_input["content"])
            return f"Wrote to {tool_input['path']}"
        except Exception as e:
            return f"Error: {e}"

    elif name == "view_schedule":
        return print_schedule_dashboard()

    elif name == "create_scheduled_task":
        task_id = tool_input["task_id"]
        time_str = tool_input["time_str"]
        freq = tool_input["frequency"]


        save_reflex_to_disk(task_id, freq, time_str)
        schedule_reflex(task_id, freq, time_str)

        return f"Successfully scheduled {task_id} for {time_str} {freq}. This will persist across restarts."

    elif name == "get_current_time":
        now = datetime.now()
        # Format: Wednesday, Feb 18, 2026 | 10:45 AM
        return now.strftime("%A, %b %d, %Y | %I:%M %p")
    elif name == "log_habit":
        return log_habit(tool_input["habit_id"], tool_input["status"], tool_input.get("date"))

    elif name == "get_calendar_events":
        logger.debug(f"Astra sent these args: {tool_input}")
        vals = list(tool_input.values())
        natural_query = vals[0] if vals else "today"
        return get_calendar_events(natural_query)

    elif name == "toggle_debug":
        status = tool_input.get("status", True)
        result = toggle_debug(status)
        return result

    return f"Unknown tool: {name}"

def load_approvals():
    if os.path.exists(APPROVALS_FILE):
        with open(APPROVALS_FILE) as f:
            return json.load(f)
    return {"allowed": [], "denied": []}

def save_approval(command, approved):
    approvals = load_approvals()
    key = "allowed" if approved else "denied"
    if command not in approvals[key]:
        approvals[key].append(command)
    with open(APPROVALS_FILE, "w") as f:
        json.dump(approvals, f, indent=2)

def check_command_safety(command):
    base_cmd = command.strip().split()[0] if command.strip() else ""
    if base_cmd in SAFE_COMMANDS:
        return "safe"
    approvals = load_approvals()
    if command in approvals["allowed"]:
        return "approved"
    return "needs_approval"
