from datetime import timedelta
import isodate


def humanize_date(duration_iso: str) -> str:
    seconds = int(isodate.parse_duration(duration_iso).total_seconds())
    readable = str(timedelta(seconds=seconds))
    return readable



