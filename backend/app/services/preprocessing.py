"""Text cleaning. Financial figures are never edited, only known extraction artefacts."""
import re

# document_loader marks every broken rupee glyph with a black square (see there).
RUPEE_PLACEHOLDER = "\u25a0"

# Indian number format always ends in a 3-digit group (1,00,000). A shorter last group
# means the value was cut off in the source PDF. We flag it and never guess the number.
TRUNCATED_AMOUNT = re.compile(r"₹\d{1,2}(?:,\d{2})*,\d{1,2}(?![\d]|,\d)")
TRUNCATED_NOTE = " [value truncated in source PDF]"


def clean_text(text: str) -> str:
    text = text.replace(RUPEE_PLACEHOLDER, "₹")
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text, flags=re.S)
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"\s+", " ", text).strip()
    return TRUNCATED_AMOUNT.sub(lambda m: m.group(0) + TRUNCATED_NOTE, text)
