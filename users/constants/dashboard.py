from datetime import date, timedelta

DATE_RANGES = {
    "today": lambda: (date.today(), date.today()),
    "30d": lambda: (date.today() - timedelta(days=30), date.today()),
    "3m": lambda: (date.today() - timedelta(days=90), date.today()),
    "6m": lambda: (date.today() - timedelta(days=180), date.today()),
    "9m": lambda: (date.today() - timedelta(days=270), date.today()),
    "1y": lambda: (date.today() - timedelta(days=365), date.today()),
}
