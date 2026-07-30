from pathlib import Path
from uuid import uuid4

from docx import Document
from pypdf import PdfReader
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_FOLDER = BASE_DIR / "knowledge_uploads"

ALLOWED_EXTENSIONS = {
    ".txt",
    ".md",
    ".pdf",
    ".docx",
}

MAX_FILE_SIZE = 10 * 1024 * 1024


class KnowledgeBaseError(Exception):
    """
    Raised when a knowledge-base document cannot
    be processed.
    """


def ensure_upload_folder() -> None:
    """
    Create the knowledge-base upload folder.
    """
    UPLOAD_FOLDER.mkdir(
        parents=True,
        exist_ok=True,
    )


def get_file_extension(
    filename: str,
) -> str:
    """
    Return a lowercase file extension.
    """
    return Path(filename).suffix.lower()


def validate_knowledge_file(
    uploaded_file: FileStorage,
) -> None:
    """
    Validate an uploaded knowledge-base document.
    """
    if uploaded_file is None:
        raise KnowledgeBaseError(
            "Select a knowledge-base file."
        )

    original_filename = (
        uploaded_file.filename or ""
    ).strip()

    if not original_filename:
        raise KnowledgeBaseError(
            "Select a knowledge-base file."
        )

    extension = get_file_extension(
        original_filename
    )

    if extension not in ALLOWED_EXTENSIONS:
        raise KnowledgeBaseError(
            "Only TXT, Markdown, PDF and DOCX "
            "files are supported."
        )

    uploaded_file.stream.seek(
        0,
        2,
    )

    file_size = uploaded_file.stream.tell()

    uploaded_file.stream.seek(0)

    if file_size <= 0:
        raise KnowledgeBaseError(
            "The uploaded file is empty."
        )

    if file_size > MAX_FILE_SIZE:
        raise KnowledgeBaseError(
            "The uploaded file must be 10 MB or smaller."
        )


def save_uploaded_file(
    uploaded_file: FileStorage,
) -> tuple[str, Path]:
    """
    Save an uploaded file using a safe unique name.

    Returns the stored filename and complete path.
    """
    ensure_upload_folder()

    original_filename = (
        uploaded_file.filename or ""
    ).strip()

    safe_name = secure_filename(
        original_filename
    )

    if not safe_name:
        raise KnowledgeBaseError(
            "The uploaded filename is invalid."
        )

    extension = get_file_extension(
        safe_name
    )

    stored_filename = (
        f"{uuid4().hex}{extension}"
    )

    stored_path = (
        UPLOAD_FOLDER
        / stored_filename
    )

    uploaded_file.save(
        stored_path
    )

    return (
        stored_filename,
        stored_path,
    )


def extract_txt_text(
    file_path: Path,
) -> str:
    """
    Extract text from TXT or Markdown documents.
    """
    try:
        return file_path.read_text(
            encoding="utf-8",
        )

    except UnicodeDecodeError:
        try:
            return file_path.read_text(
                encoding="cp1252",
            )

        except UnicodeDecodeError as exc:
            raise KnowledgeBaseError(
                "The text file encoding is not supported."
            ) from exc


def extract_pdf_text(
    file_path: Path,
) -> str:
    """
    Extract text from a PDF document.
    """
    try:
        reader = PdfReader(
            str(file_path)
        )

        pages: list[str] = []

        for page in reader.pages:
            page_text = (
                page.extract_text() or ""
            ).strip()

            if page_text:
                pages.append(
                    page_text
                )

        return "\n\n".join(
            pages
        )

    except Exception as exc:
        raise KnowledgeBaseError(
            "The PDF could not be read."
        ) from exc


def extract_docx_text(
    file_path: Path,
) -> str:
    """
    Extract paragraphs and table text from DOCX.
    """
    try:
        document = Document(
            str(file_path)
        )

        content: list[str] = []

        for paragraph in document.paragraphs:
            text = paragraph.text.strip()

            if text:
                content.append(
                    text
                )

        for table in document.tables:
            for row in table.rows:
                cells = [
                    cell.text.strip()
                    for cell in row.cells
                    if cell.text.strip()
                ]

                if cells:
                    content.append(
                        " | ".join(cells)
                    )

        return "\n\n".join(
            content
        )

    except Exception as exc:
        raise KnowledgeBaseError(
            "The DOCX document could not be read."
        ) from exc


def extract_document_text(
    *,
    file_path: Path,
    extension: str,
) -> str:
    """
    Extract text based on the document type.
    """
    if extension in {
        ".txt",
        ".md",
    }:
        text = extract_txt_text(
            file_path
        )

    elif extension == ".pdf":
        text = extract_pdf_text(
            file_path
        )

    elif extension == ".docx":
        text = extract_docx_text(
            file_path
        )

    else:
        raise KnowledgeBaseError(
            "The document type is not supported."
        )

    cleaned_text = text.strip()

    if not cleaned_text:
        raise KnowledgeBaseError(
            "No readable text was found in the document."
        )

    return cleaned_text


def process_knowledge_file(
    uploaded_file: FileStorage,
) -> dict:
    """
    Validate, save and extract an uploaded document.
    """
    validate_knowledge_file(
        uploaded_file
    )

    original_filename = (
        uploaded_file.filename or ""
    ).strip()

    extension = get_file_extension(
        original_filename
    )

    stored_filename = ""
    stored_path: Path | None = None

    try:
        stored_filename, stored_path = (
            save_uploaded_file(
                uploaded_file
            )
        )

        extracted_text = (
            extract_document_text(
                file_path=stored_path,
                extension=extension,
            )
        )

        word_count = len(
            extracted_text.split()
        )

        return {
            "title": Path(
                original_filename
            ).stem,
            "original_filename": (
                original_filename
            ),
            "stored_filename": (
                stored_filename
            ),
            "file_type": (
                extension.removeprefix(
                    "."
                ).upper()
            ),
            "content": extracted_text,
            "word_count": word_count,
        }

    except Exception:
        if (
            stored_path is not None
            and stored_path.exists()
        ):
            stored_path.unlink()

        raise


def delete_stored_file(
    stored_filename: str,
) -> None:
    """
    Delete a stored knowledge-base file.
    """
    if not stored_filename:
        return

    file_path = (
        UPLOAD_FOLDER
        / stored_filename
    )

    if file_path.exists():
        file_path.unlink()