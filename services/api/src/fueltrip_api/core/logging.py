"""Privacy-preserving logging.

Never log precise coordinates, search text, route geometry or anything that links trips to a person.
The filter below scrubs known sensitive keys and coordinate-like numbers from every record.
"""

from __future__ import annotations

import logging
import re

SENSITIVE_KEYS = ("lat", "lon", "lng", "latitude", "longitude", "q", "query", "text", "geometry",
                  "coordinates", "route", "start", "destination", "user_mileage", "user_price", "ip")
_KEY_RE = re.compile(r"(?i)\b(" + "|".join(SENSITIVE_KEYS) + r")\b(\s*[=:]\s*)([^&\s,;}]+)")
# Decimal degrees with 3+ decimals (e.g. 17.3850) are treated as coordinates.
_COORD_RE = re.compile(r"(?<![\w.])-?\d{1,3}\.\d{3,}(?![\w.])")


def scrub(message: str) -> str:
    message = _KEY_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}[redacted]", message)
    return _COORD_RE.sub("[redacted]", message)


class PrivacyFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        # Scrub the template and each argument in place; formatters such as uvicorn's access log expect the
        # original args tuple shape, so it must be preserved.
        if isinstance(record.msg, str):
            record.msg = scrub(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(scrub(a) if isinstance(a, str) else a for a in record.args)
        elif isinstance(record.args, dict):
            record.args = {k: scrub(v) if isinstance(v, str) else v for k, v in record.args.items()}
        return True


def configure_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    root.setLevel(level)
    if not any(isinstance(f, PrivacyFilter) for h in root.handlers for f in h.filters):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        handler.addFilter(PrivacyFilter())
        root.handlers = [handler]
    # uvicorn's access log prints full URLs including query strings; scrub it too.
    for name in ("uvicorn.access", "uvicorn.error", "httpx"):
        lg = logging.getLogger(name)
        if not any(isinstance(f, PrivacyFilter) for f in lg.filters):
            lg.addFilter(PrivacyFilter())
