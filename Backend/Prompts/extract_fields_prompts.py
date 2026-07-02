def build_extraction_prompt(raw_text: str, target_fields: list, ocr_used: bool) -> str:
    field_names = [f["field"] for f in target_fields]

    prompt = (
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

    if ocr_used:
        prompt += (
            "\nNote: this text was extracted via OCR and may contain character "
            "recognition errors, garbled numbers, or spacing issues. Do your "
            "best to interpret the intended values.\n"
        )

    prompt += "\nDocument:\n" + raw_text
    return prompt