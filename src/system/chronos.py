from dateparser import DateDataParser
from datetime import timedelta
import calendar

def get_range(natural_query: str):
    ddp = DateDataParser(settings={'PREFER_DATES_FROM': 'future', 'PREFER_DAY_OF_MONTH': 'first'})
    date_data = ddp.get_date_data(natural_query)
    if not date_data or not date_data.date_obj:
        return f"I couldn't figure out the timeframe for '{natural_query}'."

    base_date = date_data.date_obj.date()
    period = date_data.period  # This will be 'month', 'day', or 'year'
    query_lower = natural_query.lower()

    # List of months to catch "June 2026" or "May"
    month_names = [
        "january", "february", "march", "april", "may", "june",
        "july", "august", "september", "october", "november", "december",
        "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "oct", "nov", "dec"
    ]

    is_month_query = "month" in query_lower or any(m in query_lower for m in month_names)
    # 2. Determine the Window (Start and End)
    if period == 'year' or "year" in query_lower:
        start_range = base_date.replace(month=1, day=1)
        end_range = base_date.replace(month=12, day=31)
    elif period == 'month' or is_month_query:
        start_range = base_date.replace(day=1)
        _, last_day = calendar.monthrange(start_range.year, start_range.month)
        end_range = start_range.replace(day=last_day)
    elif period == 'week' or "week" in query_lower:
        # Align to Monday-Sunday
        start_range = base_date - timedelta(days=base_date.weekday())
        end_range = start_range + timedelta(days=6)
    else:
        # Single day
        start_range = end_range = base_date

    return start_range, end_range
