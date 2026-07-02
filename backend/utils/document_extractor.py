from pathlib import Path
from uuid import uuid4

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from utils.pdf_reader import PDFReader
from utils.word_reader import WordReader


SUPPORTED_DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".txt"}


class DocumentExtractionError(ValueError):
    pass


def extract_text_from_file(file_path: str) -> str:
    path = Path(file_path)
    extension = path.suffix.lower()

    if extension not in SUPPORTED_DOCUMENT_EXTENSIONS:
        raise DocumentExtractionError(
            "Unsupported file format. Upload a PDF, DOCX, or TXT file."
        )

    try:
        if extension == ".pdf":
            text = PDFReader.read_pdf(str(path))
        elif extension == ".docx":
            text = WordReader.read_docx(str(path))
        else:
            text = path.read_text(encoding="utf-8").strip()
    except UnicodeDecodeError as exc:
        raise DocumentExtractionError("TXT file must be valid UTF-8 text") from exc
    except ValueError as exc:
        raise DocumentExtractionError(str(exc)) from exc
    except OSError as exc:
        raise DocumentExtractionError("Unable to read uploaded file") from exc

    if not text:
        raise DocumentExtractionError("Uploaded file does not contain readable text")

    return text


def normalize_raw_text(raw_text: str | None) -> str:
    text = (raw_text or "").strip()
    if not text:
        raise DocumentExtractionError("Job description text is required")
    return text


def extract_text_from_upload(
    uploaded_file: FileStorage,
    upload_folder: str | Path,
    empty_message: str = "Uploaded file is empty",
) -> tuple[str, str, str]:
    original_filename = secure_filename(uploaded_file.filename or "")
    if not original_filename:
        raise DocumentExtractionError("Uploaded file must have a filename")

    extension = Path(original_filename).suffix.lower()
    if extension not in SUPPORTED_DOCUMENT_EXTENSIONS:
        raise DocumentExtractionError(
            "Unsupported file format. Upload a PDF, DOCX, or TXT file."
        )

    uploaded_file.stream.seek(0, 2)
    file_size = uploaded_file.stream.tell()
    uploaded_file.stream.seek(0)
    if file_size == 0:
        raise DocumentExtractionError(empty_message)

    upload_path = Path(upload_folder)
    upload_path.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid4().hex}_{original_filename}"
    stored_path = upload_path / stored_filename

    try:
        uploaded_file.save(stored_path)
    except OSError as exc:
        raise DocumentExtractionError("Unable to save uploaded file") from exc

    text = extract_text_from_file(str(stored_path))
    return text, original_filename, str(stored_path)
