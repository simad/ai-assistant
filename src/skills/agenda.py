import os
from icalevents.icalevents import events
from datetime import datetime, time, timedelta
from src.system.chronos import get_range

# Private iCal feed URL, supplied via env var (never committed).
ICAL_URL = os.environ.get("ASTRA_ICAL_URL", "")

def get_calendar_events(natural_query="today"):
    """Fetches and formats events for a timeframe from a private iCal feed."""
    if not ICAL_URL:
        return "No calendar configured. Set ASTRA_ICAL_URL to an iCal feed URL."
    try:
        start_range, end_range = get_range(natural_query)
        start = datetime.combine(start_range, time.min)
        end = datetime.combine(end_range, time.max)
        events_for_timeframe = events(url=ICAL_URL, start=start, end=end)
        if not events_for_timeframe:
            return "No events scheduled for today!"
        # Sort by start time
        sorted_events = sorted(events_for_timeframe, key=lambda x: x.start)

        agenda = [f"📅 Agenda for {start_range} to {end_range}:"]
        for ev in sorted_events:
            start_str = ev.start.strftime("%A, %b %d @ %H:%M")

            # Check if there's an end time and if it differs from the start
            if ev.end and ev.end != ev.start:
                # If it's the same day, we only need the time for the end
                if ev.end.date() == ev.start.date():
                    end_str = ev.end.strftime("%H:%M")
                else:
                    # If it spans multiple days (like a weekend trek)
                    end_str = ev.end.strftime("%b %d @ %H:%M")

                timestamp = f"{start_str} - {end_str}"
            else:
                timestamp = start_str

            agenda.append(f"- {timestamp}: {ev.summary}")

        return "\n".join(agenda)
    except Exception as e:
        return f"Could not sync calendar: {str(e)}"
