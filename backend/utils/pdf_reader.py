import fitz


class PDFReader:

    @staticmethod
    def read_pdf(path: str) -> str:
        text = ""

        try:
            pdf = fitz.open(path)
        except Exception as exc:
            raise ValueError("Invalid or unreadable PDF file") from exc

        try:
            for page in pdf:
                text += page.get_text()
        finally:
            pdf.close()

        text = text.strip()
        if not text:
            raise ValueError("PDF does not contain readable text")

        return text
