from datetime import datetime
import os
import subprocess
from config import APPROVALS_FILE, WORKSPACE
from src.system.logger import logger
from src.brain.memory import update_memory, save_memory, search_memory
from src.brain.autonomic import save_reflex_to_disk, print_schedule_dashboard, schedule_reflex
from src.skills.habits import log_habit
from src.skills.obsidian import query_obsidian_tasks, get_journal_insights
from src.skills.agenda import get_calendar_events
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
    # {
    #     "type": "function",
    #     "function": {
    #         "name": "save_memory",
    #         "description": "Save important info to memory. This has priority over update_memory, unless you already have stored a similar fact you need to update. Use this for new information. Fast and efficient. Talk about the user in third person, calling them by name. Use this tool when the user asks you to remember or memorise something.",
    #         "parameters": {
    #             "type": "object",
    #             "properties": {
    #                 "key": {"type": "string"},
    #                 "content": {"type": "string"}
    #             },
    #             "required": ["key", "content"]
    #         }
    #     }
    # },
    # {
    #     "type": "function",
    #     "function": {
    #         "name": "memory_search",
    #         "description": "Search long-term memory. ALWAYS use this before save_memory or update_memory to decide whether it's a new fact or something you need to update.",
    #         "parameters": {
    #             "type": "object",
    #             "properties": {"query": {"type": "string"}},
    #             "required": ["query"]
    #         }
    #     }
    # },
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
            "name": "ingest_bugger",
            "description": "Reads the 'buffer.md' file where the user pastes large amounts of data. Use this for bulk context updates.",
            "parameters": {
                "type": "object",
                "properties": {
                    "target_memory_key": {
                        "type": "string",
                        "description": "The memory key to save this data under (e.g., 'past_context')"
                    }
                },
                "required": ["target_memory_key"]
            }
        }
    },
    # {
    #     "type": "function",
    #     "function": {
    #         "name": "update_memory",
    #         "description": "Updates an existing memory file by replacing or modifying specific facts. Use 'preserve' for timelines/logs, and 'replace' for facts that are no longer true (e.g., a changed address or a corrected typo). DO NOT use this for habit logs tracking, use 'log_habit' instead.",
    #         "parameters": {
    #             "type": "object",
    #             "properties": {
    #                 "key": {"type": "string", "description": "The memory key to update (e.g., 'gym-stats')"},
    #                 "new_info": {"type": "string", "description": "The new data to integrate (e.g., 'Squat PR is now 85kg')"},
    #                 "update_type": {
    #                     "type": "string",
    #                     "enum": ["preserve", "replace"],
    #                     "description": "'preserve' adds to the history; 'replace' overwrites the old fact with the new one."
    #                 }
    #             },
    #             "required": ["key", "new_info", "update_type"]
    #         }
    #     }
    # },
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
        "function": {
            "name": "query_obsidian_tasks",
            "description": "Searches Obsidian for tasks using 📅 (due), ⏳ (scheduled), or 🛫 (start) emojis. Use this to answer 'What do I have to do today?. Supports natural language like 'tomorrow', 'next Friday', 'overdue', or 'March 1st'.' ",
            "parameters": {
                "type": "object",
                "properties": {
                    "natural_query": {
                        "type": "string",
                        "description": "The date or timeframe the user is asking about.",
                        "default": "today"
                    }
                }
            }
        }
    },
    {
        "type": "function",
        "function":  {
            "name": "get_journal_insights",
            "description": "Fetches raw text from the '## ✍️ Journal' section of Obsidian daily notes across a specified timeframe for pattern analysis and life-tracking. Use whenever the user asks about journal insights or retrieving journal entries or reading the journal",
            "parameters": {
                "type": "object",
                "properties": {
                    "natural_query": {
                        "type": "string",
                        "description": "The timeframe to analyze (e.g., 'today', 'last 3 days', 'this week', 'last month').",
                        "default": "last 7 days"
                    }
                },
                "required": ["natural_query"]
            }
        },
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
        "name": "toggle_debug",
        "description": "Enables or disables verbose system debug logs in the terminal. Call this if the user asks to 'turn on debug' or 'turn off debug'.",
        "parameters": {
            "type": "object",
            "properties": {
                "status": { "type": "boolean" }
            },
            "required": ["status"]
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

    elif name == "save_memory":
        success = save_memory(tool_input["key"], tool_input["content"])
        return "Memory saved successfully" if success else "Failed to save memory"

    elif name == "update_memory":
        success = update_memory(tool_input["key"], tool_input["new_info"], tool_input["update_type"])
        return "Memory updated successfully" if success else "Failed to update memory"

    elif name == "memory_search":
        print(search_memory(tool_input["query"]))
        return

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
        habit_id = tool_input["habit_id"]
        status = tool_input["status"]
        date = tool_input["date"]
        return log_habit(habit_id, status, date)

    elif name == "query_obsidian_tasks":
        logger.debug(f"Astra sent these args: {tool_input}")
        vals = list(tool_input.values())
        natural_query = vals[0] if vals else "today"
        return query_obsidian_tasks(natural_query)

    elif name == "get_journal_insights":
        logger.debug(f"Astra sent these args: {tool_input}")
        vals = list(tool_input.values())
        natural_query = vals[0] if vals else "today"
        return get_journal_insights(natural_query)

    elif name == "get_calendar_events":
        logger.debug(f"Astra sent these args: {tool_input}")
        vals = list(tool_input.values())
        natural_query = vals[0] if vals else "today"
        return get_calendar_events(natural_query)

    elif name == "ingest_buffer":
        buffer_path = os.path.join(WORKSPACE, "buffer.md")
        target_key = tool_input["target_memory_key"]

        if not os.path.exists(buffer_path) or os.path.getsize(buffer_path) == 0:
            return "Error: buffer.md is empty or missing. Please paste data there first."

        try:
            with open(buffer_path, "r") as f:
                content = f.read()

            # Use our existing memory saving logic (which now appends!)
            result = execute_tool("save_memory", {"key": target_key, "content": content})

            # Clear the buffer so it's ready for the next batch
            with open(buffer_path, "w") as f: f.write("")

            return f"Bulk ingestion successful! {result}. Scratchpad cleared."
        except Exception as e:
            return f"Ingestion failed: {e}"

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
