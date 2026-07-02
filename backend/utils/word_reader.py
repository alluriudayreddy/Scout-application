from docx import Document


class WordReader:

    @staticmethod
    def read_docx(path: str) -> str:
        try:
            doc = Document(path)
        except Exception as exc:
            raise ValueError("Invalid or unreadable DOCX file") from exc

        text = "\n".join(para.text for para in doc.paragraphs).strip()

        if not text:
            raise ValueError("DOCX does not contain readable text")

        return text
