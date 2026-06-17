import re
import os
import subprocess
from datetime import datetime, date, timedelta
import calendar
import dateparser
from src.system.logger import logger
from src.system.chronos import get_range

# Path to your Obsidian vault, supplied via env var (never committed).
VAULT_PATH = os.environ.get("ASTRA_VAULT_PATH", "")

def query_obsidian_tasks(natural_query="today"):
    if not VAULT_PATH:
        return "No Obsidian vault configured. Set ASTRA_VAULT_PATH to your vault directory."
    path = VAULT_PATH
    # Pattern to find the date marker and emoji on a task line
    date_marker_pattern = re.compile(r'([📅⏳🛫])\s*(\d{4}-\d{2}-\d{2})')
    start_range, end_range = get_range(natural_query)
    logger.debug(f"Searching range {start_range} to {end_range}")

    # 3. Execution
    grep_cmd = f'grep -rE "📅|⏳|🛫" {path}'
    raw_output = subprocess.getoutput(grep_cmd).split('\n')

    results = []
    for line in raw_output:
        if ":" not in line or "- [ ]" not in line: continue
        filename, content = line.split(":", 1)

        date_match = date_marker_pattern.search(content)
        if date_match:
            emoji, date_str = date_match.groups()
            try:
                task_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except: continue

            if start_range <= task_date <= end_range:
                # Clean up display text (remove emoji/date from the string for readability)
                display_text = date_marker_pattern.sub('', content.replace("- [ ]", "")).strip()
                priority = "🔺" if "🔺" in content else ""
                results.append(f"{priority} ({emoji} {date_str}) {display_text} [{filename.split('/')[-1]}]")

    if not results:
        return f"No tasks found for {natural_query} ({start_range} to {end_range})."

    # Sort results by date so the list makes sense
    results.sort()
    return "\n".join(results)

def get_journal_insights(natural_query="last 7 days"):
    """
    Extracts content under the '## ✍️ Journal' header from daily notes within a range.
    """
    if not VAULT_PATH:
        return "No Obsidian vault configured. Set ASTRA_VAULT_PATH to your vault directory."
    start_range, end_range = get_range(natural_query)
    current_date = start_range
    journal_entries = []

    while current_date <= end_range:
        # Construct the file path for the daily note
        file_name = f"{current_date.strftime('%Y-%m-%d')}.md"
        file_path = os.path.join(VAULT_PATH, "Journal", file_name)

        if os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

                # Regex logic:
                # Find '## ✍️ Journal' and grab everything until the next '##' or end of file
                pattern = r"## ✍️ Journal\s*(.*?)(?=\n##|$)"
                match = re.search(pattern, content, re.DOTALL)

                if match and match.group(1).strip():
                    entry = match.group(1).strip()
                    date_header = current_date.strftime('%A, %b %d, %Y')
                    journal_entries.append(f"### {date_header}\n{entry}")

        current_date += timedelta(days=1)

    if not journal_entries:
        return f"I couldn't find any journal entries for {natural_query}."

    return "\n\n---\n\n".join(journal_entries)
