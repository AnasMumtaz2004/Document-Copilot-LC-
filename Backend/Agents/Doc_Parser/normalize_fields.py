import re
from dateutil import parser as date_parser


def normalize_value(value, field_type):
    if value is None or value == "":
        return None

    if field_type == "number":
        cleaned = re.sub(r"[^\d.\-]", "", str(value))
        if cleaned == "":
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None

    if field_type == "date":
        try:
            parsed = date_parser.parse(str(value))
            return parsed.strftime("%Y-%m-%d")
        except (ValueError, OverflowError):
            return None

    if field_type == "string":
        return str(value).strip()

    # unknown type in schema, just pass it through
    return value
