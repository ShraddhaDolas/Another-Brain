from pathlib import Path

import ebooklib
from bs4 import BeautifulSoup
from docx import Document as WordDocument
from ebooklib import epub
from langchain_core.documents import Document
from pypdf import PdfReader


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".epub", ".txt", ".md"}


def _text_document(text: str, filename: str, **metadata: int | str) -> Document:
    content = text.strip()
    return Document(page_content=content, metadata={"source": filename, **metadata})


def load_document(path: Path, filename: str) -> list[Document]:
    extension = path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {extension or 'no extension'}")

    pages: list[Document] = []
    if extension == ".pdf":
        reader = PdfReader(str(path))
        if reader.is_encrypted:
            raise ValueError("Password-protected PDFs are not supported.")
        pages = [
            _text_document(page.extract_text() or "", filename, page=number)
            for number, page in enumerate(reader.pages, start=1)
        ]
    elif extension == ".docx":
        word = WordDocument(str(path))
        sections = [paragraph.text for paragraph in word.paragraphs if paragraph.text.strip()]
        for table in word.tables:
            sections.extend(
                " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                for row in table.rows
            )
        pages = [_text_document("\n".join(sections), filename)]
    elif extension == ".epub":
        book = epub.read_epub(str(path))
        for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
            if isinstance(item, epub.EpubNav) or "nav" in getattr(item, "properties", []):
                continue
            text = BeautifulSoup(item.get_content(), "html.parser").get_text(" ", strip=True)
            if text:
                pages.append(_text_document(text, filename, section=item.get_name()))
    else:
        text = path.read_text(encoding="utf-8-sig")
        pages = [_text_document(text, filename)]

    pages = [document for document in pages if document.page_content]
    if not pages:
        raise ValueError(
            "No readable text was found. Scanned PDFs need OCR before they can be indexed."
        )
    return pages
