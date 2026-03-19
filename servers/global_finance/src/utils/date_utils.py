from datetime import datetime
import pytz
import sys


def _log(message: str) -> None:
    print(message, file=sys.stderr)

def format_to_kst(date_obj):
    """
    Convert a datetime object (UTC or EST/EDT) to KST string format.
    
    Args:
        date_obj (datetime or str): Datetime object or string to convert
        
    Returns:
        str: Formatted date string in KST (YYYY-MM-DD HH:MM:SS KST)
    """
    try:
        if isinstance(date_obj, str):
            # Try parsing if it's a string (assuming ISO format or similar)
            # This is a basic fallback; yfinance usually gives datetime objects
            try:
                date_obj = datetime.fromisoformat(date_obj.replace('Z', '+00:00'))
            except ValueError:
                return str(date_obj) # Return original if parsing fails

        if date_obj.tzinfo is None:
            # Assume UTC if naive, or could be EST. yfinance news usually has timezone info.
            # If naive, we'll assume UTC for safety to avoid errors, or just localize to UTC first.
            date_obj = pytz.utc.localize(date_obj)
            
        kst = pytz.timezone('Asia/Seoul')
        date_kst = date_obj.astimezone(kst)
        
        return date_kst.strftime('%Y-%m-%d %H:%M:%S KST')
    except Exception as e:
        _log(f"Error converting date: {e}")
        return str(date_obj)
