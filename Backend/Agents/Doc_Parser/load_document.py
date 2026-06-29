import pdfplumber


def get_raw_text(doc):
    # doc is a row from raw_documents (already has raw_text if upload step extracted it)
    raw_text = doc["raw_text"]
    if raw_text:
        return raw_text

    file_path = doc["file_path"]
    text = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"

    return text
