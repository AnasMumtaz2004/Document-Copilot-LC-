from Agents.Doc_Parser import load_document
from Agents.Doc_Parser import extract_fields
from Agents.Doc_Parser import normalize_fields


def parse_document(doc, schema=None):
    """
    Dynamically parse a document — extracts all fields the LLM finds.
    `schema` is accepted for compatibility but no longer gates what gets extracted.
    It can be used later for cross-document validation.
    """
    raw_text = load_document.get_raw_text(doc)
    if not raw_text:
        return {}

    # LLM discovers all fields in the document
    raw_values = extract_fields.call_llm_extract(raw_text)

    # Normalize values where we can infer the type
    result = {}
    for field_name, raw_val in raw_values.items():
        field_type = _infer_type(field_name, raw_val)
        result[field_name] = normalize_fields.normalize_value(raw_val, field_type)

    return result


def _infer_type(field_name, value):
    """Infer field type from name and value heuristics."""
    date_keywords = ["date", "expiry", "shipment", "issued", "maturity"]
    number_keywords = ["amount", "quantity", "weight", "packages", "insured"]

    name_lower = field_name.lower()
    if any(k in name_lower for k in date_keywords):
        return "date"
    if any(k in name_lower for k in number_keywords):
        return "number"
    return "string"
