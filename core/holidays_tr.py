"""Calendar helper; operator can verify exceptional official holidays."""
from datetime import date, time
import holidays

def official_holiday(day: date, hour: time):
    calendar = holidays.country_holidays("TR", years=day.year, language="tr")
    if day.month == 10 and day.day == 28:
        return hour >= time(13), "28 Ekim / October 28"
    name = calendar.get(day)
    if name:
        if "arife" in name.lower() or "arefe" in name.lower():
            return hour >= time(13), name
        return True, name
    return False, ""
