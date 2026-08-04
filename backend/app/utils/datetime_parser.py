"""
Date/time parsing utilities for the booking system.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
import re


def parse_datetime(text: str) -> Optional[Tuple[datetime, datetime]]:
    """
    Parse a date/time string into start and end datetime objects.
    
    Args:
        text: Natural language date/time string
        
    Returns:
        Tuple of (start_time, end_time) or None if parsing fails
    """
    text = text.lower().strip()
    now = datetime.now(timezone.utc)
    
    # Today
    if "today" in text:
        # Extract time
        time_match = re.search(r'(\d{1,2}):(\d{2})\s*(am|pm)?', text)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2))
            period = time_match.group(3)
            
            if period == "pm" and hour != 12:
                hour += 12
            elif period == "am" and hour == 12:
                hour = 0
            
            start = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            end = start + timedelta(hours=1)  # Default 1 hour appointment
            return (start, end)
    
    # Tomorrow
    elif "tomorrow" in text:
        time_match = re.search(r'(\d{1,2}):(\d{2})\s*(am|pm)?', text)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2))
            period = time_match.group(3)
            
            if period == "pm" and hour != 12:
                hour += 12
            elif period == "am" and hour == 12:
                hour = 0
            
            tomorrow = now + timedelta(days=1)
            start = tomorrow.replace(hour=hour, minute=minute, second=0, microsecond=0)
            end = start + timedelta(hours=1)
            return (start, end)
    
    # Day of week
    days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for i, day in enumerate(days):
        if day in text:
            time_match = re.search(r'(\d{1,2}):(\d{2})\s*(am|pm)?', text)
            if time_match:
                hour = int(time_match.group(1))
                minute = int(time_match.group(2))
                period = time_match.group(3)
                
                if period == "pm" and hour != 12:
                    hour += 12
                elif period == "am" and hour == 12:
                    hour = 0
                
                # Calculate days until target day
                current_day = now.weekday()
                days_until = (i - current_day) % 7
                if days_until == 0:
                    days_until = 7  # Next week if today
                
                target_date = now + timedelta(days=days_until)
                start = target_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
                end = start + timedelta(hours=1)
                return (start, end)
    
    # Specific date (MM/DD or MM-DD)
    date_match = re.search(r'(\d{1,2})[/-](\d{1,2})', text)
    if date_match:
        month = int(date_match.group(1))
        day = int(date_match.group(2))
        
        time_match = re.search(r'(\d{1,2}):(\d{2})\s*(am|pm)?', text)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2))
            period = time_match.group(3)
            
            if period == "pm" and hour != 12:
                hour += 12
            elif period == "am" and hour == 12:
                hour = 0
            
            try:
                start = datetime(now.year, month, day, hour, minute, tzinfo=timezone.utc)
                if start < now:
                    start = start.replace(year=now.year + 1)
                end = start + timedelta(hours=1)
                return (start, end)
            except ValueError:
                pass
    
    return None
