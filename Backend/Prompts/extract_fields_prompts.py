def build_extraction_prompt(raw_text: str) -> str:
    return (
        "You are a trade finance document parser.\n"
        "Extract ALL fields and values present in the document below.\n"
        "Return ONLY a flat JSON object where keys are snake_case field names "
        "and values are the extracted values. Use null for any field that is "
        "present but unreadable. Do NOT include prose, markdown, or explanation.\n\n"
        "Rules:\n"
        "- Use snake_case for all keys (e.g. invoice_number, port_of_loading)\n"
        "- Dates must be in YYYY-MM-DD format\n"
        "- Amounts must be numeric (no currency symbols)\n"
        "- Extract every field you can see — do not skip any\n\n"
        "Document:\n" + raw_text
    )
