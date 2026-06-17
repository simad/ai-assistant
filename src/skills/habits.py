import json
import os
from datetime import datetime, timedelta
from config import HABITS_FILE

def load_habits():
    if not os.path.exists(HABITS_FILE):
        return {"habits": {}}
    with open(HABITS_FILE, 'r') as f:
        return json.load(f)

def save_habits(data):
    with open(HABITS_FILE, 'w') as f:
        json.dump(data, f, indent=4)

def log_habit(habit_id, status, date=None):
    date = date or datetime.now().strftime("%Y-%m-%d")
    data = load_habits() # Load your JSON format

    if habit_id in data["habits"]:
        # Update only the logs for the specific date
        data["habits"][habit_id]["logs"][date] = status
        save_habits(data)

        # Calculate streak for Astra to report back
        streak = calculate_streak(data["habits"][habit_id]["logs"])
        return f"Logged {status} for {habit_id}. Current streak: {streak} days! 🚀"

    return f"Error: Habit '{habit_id}' not found in configuration."

def calculate_streak(logs):
    """Calculates streak backward from today. 'skip' bridges the gap."""
    today = datetime.now().date()
    streak = 0
    current_date = today

    # Sort dates to ensure we look at the most recent first
    sorted_dates = sorted(logs.keys(), reverse=True)
    if not sorted_dates: return 0

    # If the most recent log isn't today or yesterday, streak is likely 0
    # (Unless you want to allow a 1-day grace period for logging)

    check_date = today
    while True:
        d_str = check_date.strftime("%Y-%m-%d")
        status = logs.get(d_str)

        if status == "yes":
            streak += 1
        elif status == "skip":
            pass # Keep going, don't break, don't increment
        else:
            # If it's "no" or missing data, the streak ends
            if check_date != today: # Allow today to be empty without breaking streak
                break
        check_date -= timedelta(days=1)

    return streak

def render_dashboard():
    data = load_habits()
    if not data["habits"]:
        return "No habits tracked yet. Start by saying 'I went to the gym today'!"

    header = f"\n📊 ASTRA HABIT DASHBOARD | {datetime.now().strftime('%b %d, %Y')}"
    sep = "-" * 55
    output = [header, sep, f"{'Habit':<15} | M | T | W | T | F | S | S | Streak"]
    output.append(sep)

    # Get start of current week (Monday)
    today = datetime.now()
    start_of_week = today - timedelta(days=today.weekday())

    icons = {"yes": "✅", "no": "❌", "skip": "💤", None: "· "}

    for h_id, h_data in data["habits"].items():
        row = f"{h_data['name']:<15} |"
        for i in range(7):
            day_date = (start_of_week + timedelta(days=i)).strftime("%Y-%m-%d")
            status = h_data["logs"].get(day_date)
            row += f" {icons[status]} |"

        streak = calculate_streak(h_data["logs"])
        row += f" 🔥 {streak}"
        output.append(row)

    output.append(sep)
    output.append("Legend: ✅ Yes | ❌ No | 💤 Skip | · Pending")
    return "\n".join(output)
