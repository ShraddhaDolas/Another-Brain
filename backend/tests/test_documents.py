from pathlib import Path

from docx import Document as WordDocument
from ebooklib import epub
import pytest

from app.documents import load_document


def test_loads_plain_text_and_markdown(tmp_path: Path) -> None:
    text_file = tmp_path / "notes.txt"
    text_file.write_text("A useful note.", encoding="utf-8")
    markdown_file = tmp_path / "notes.md"
    markdown_file.write_text("# A heading\n\nSome notes.", encoding="utf-8")

    text_docs = load_document(text_file, text_file.name)
    markdown_docs = load_document(markdown_file, markdown_file.name)

    assert text_docs[0].page_content == "A useful note."
    assert markdown_docs[0].page_content == "# A heading\n\nSome notes."
    assert markdown_docs[0].metadata["source"] == "notes.md"


def test_loads_docx_paragraphs_and_tables(tmp_path: Path) -> None:
    path = tmp_path / "report.docx"
    word = WordDocument()
    word.add_paragraph("Quarterly report")
    table = word.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Revenue"
    table.cell(0, 1).text = "$42"
    word.save(path)

    documents = load_document(path, path.name)

    assert "Quarterly report" in documents[0].page_content
    assert "Revenue | $42" in documents[0].page_content


def test_loads_epub_chapters(tmp_path: Path) -> None:
    path = tmp_path / "book.epub"
    book = epub.EpubBook()
    book.set_identifier("book-test")
    book.set_title("Test book")
    book.set_language("en")
    chapter = epub.EpubHtml(title="Chapter One", file_name="chapter1.xhtml", lang="en")
    chapter.content = "<html><body><h1>Chapter One</h1><p>Grounded text.</p></body></html>"
    book.add_item(chapter)
    book.spine = ["nav", chapter]
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    epub.write_epub(str(path), book)

    documents = load_document(path, path.name)

    assert len(documents) == 1
    assert documents[0].page_content == "Chapter One Grounded text."
    assert documents[0].metadata["source"] == path.name


def test_rejects_unsupported_and_empty_documents(tmp_path: Path) -> None:
    unsupported = tmp_path / "file.rtf"
    unsupported.write_text("not parsed", encoding="utf-8")
    empty = tmp_path / "empty.txt"
    empty.write_text(" \n", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported file type"):
        load_document(unsupported, unsupported.name)
    with pytest.raises(ValueError, match="No readable text"):
        load_document(empty, empty.name)
