from __future__ import annotations

import base64
import json
from pathlib import Path

import ollama
import pymupdf

from docx import Document
from openpyxl import Workbook, load_workbook

from .config import MODELS
from .file_manager import safe_path


DOC_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".xlsx",
}

IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp",
}


# ============================================================
# VISION MODEL
# ============================================================

def _vision_model() -> str:
    return MODELS["vision"].name


def _ocr_bytes(
    image_bytes: bytes,
    instruction: str,
) -> str:

    encoded = base64.b64encode(
        image_bytes
    ).decode("ascii")

    response = ollama.chat(
        model=_vision_model(),
        messages=[
            {
                "role": "user",
                "content": instruction,
                "images": [encoded],
            }
        ],
        options={
            "num_ctx": 8192,
        },
    )

    return (
        response
        .get("message", {})
        .get("content", "")
        .strip()
    )


# ============================================================
# PDF
# ============================================================

def pdf_info(path: str) -> str:

    target = safe_path(path)

    if not target.is_file():
        raise FileNotFoundError(path)

    doc = pymupdf.open(
        str(target)
    )

    return (
        f"{path}: "
        f"{doc.page_count} pages"
    )


def _render_page(
    path: str,
    page: int,
):

    target = safe_path(path)

    if not target.is_file():
        raise FileNotFoundError(path)

    doc = pymupdf.open(
        str(target)
    )

    page = int(page or 1)

    if page < 1 or page > doc.page_count:
        raise ValueError(
            f"page {page} out of range "
            f"(1-{doc.page_count})"
        )

    return doc[page - 1]


def read_pdf(
    path: str,
    page: int = 1,
) -> str:

    page_obj = _render_page(
        path,
        page,
    )

    text = page_obj.get_text().strip()

    if text:
        return text

    return _ocr_bytes(
        page_obj
        .get_pixmap(dpi=150)
        .tobytes("png"),
        (
            "This is a rendered PDF page. "
            "Extract all readable text verbatim, "
            "preserving reading order and line breaks. "
            "If there is no text, describe the page briefly."
        ),
    )


def ocr_pdf_page(
    path: str,
    page: int = 1,
) -> str:

    page_obj = _render_page(
        path,
        page,
    )

    return _ocr_bytes(
        page_obj
        .get_pixmap(dpi=150)
        .tobytes("png"),
        (
            "This is a rendered PDF page. "
            "Extract all readable text verbatim, "
            "preserving reading order and line breaks."
        ),
    )


def summarize_pdf_page(
    path: str,
    page: int = 1,
) -> str:

    page_obj = _render_page(
        path,
        page,
    )

    return _ocr_bytes(
        page_obj
        .get_pixmap(dpi=150)
        .tobytes("png"),
        (
            "This is a rendered PDF page. "
            "Summarize what this page is about "
            "in 2-4 sentences. "
            "Name the main topic/title and key points."
        ),
    )


# ============================================================
# IMAGE OCR
# ============================================================

def ocr_image(path: str) -> str:

    target = safe_path(path)

    if not target.is_file():
        raise FileNotFoundError(path)

    return _ocr_bytes(
        target.read_bytes(),
        (
            "Extract all text from this image verbatim. "
            "Preserve reading order and line breaks. "
            "If there is no text, describe the image in one line."
        ),
    )


# ============================================================
# DOCX
# ============================================================

def read_docx(path: str) -> str:

    target = safe_path(path)

    if not target.is_file():
        raise FileNotFoundError(path)

    doc = Document(
        str(target)
    )

    parts = [
        p.text
        for p in doc.paragraphs
        if p.text.strip()
    ]

    for index, table in enumerate(
        doc.tables,
        start=1,
    ):

        parts.append(
            f"[table {index}]"
        )

        for row in table.rows:

            parts.append(
                " | ".join(
                    cell.text
                    for cell in row.cells
                )
            )

    return (
        "\n".join(parts)
        if parts
        else "(empty document)"
    )


def write_docx(
    path: str,
    content: str,
) -> str:

    if not str(content or "").strip():
        raise ValueError(
            "refusing to write an empty "
            "Word document."
        )

    target = safe_path(path)

    target.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    doc = Document()

    for raw in str(
        content
    ).splitlines():

        line = raw.strip()

        if line.startswith("### "):

            doc.add_heading(
                line[4:],
                level=3,
            )

        elif line.startswith("## "):

            doc.add_heading(
                line[3:],
                level=2,
            )

        elif line.startswith("# "):

            doc.add_heading(
                line[2:],
                level=1,
            )

        elif line.startswith(
            ("- ", "* ")
        ):

            doc.add_paragraph(
                line[2:],
                style="List Bullet",
            )

        elif line:

            doc.add_paragraph(line)

    doc.save(str(target))

    return (
        f"wrote Word document {path}"
    )


# ============================================================
# XLSX
# ============================================================

def _parse_rows(rows) -> list:

    if isinstance(rows, str):

        try:
            rows = json.loads(rows)
        except Exception:
            pass

    if (
        not isinstance(rows, list)
        or not all(
            isinstance(row, list)
            for row in rows
        )
    ):
        raise ValueError(
            "write_xlsx requires rows "
            "as a JSON array of arrays."
        )

    return rows


def read_xlsx(
    path: str,
    sheet: str = "",
) -> str:

    target = safe_path(path)

    if not target.is_file():
        raise FileNotFoundError(path)

    workbook = load_workbook(
        str(target),
        data_only=True,
    )

    names = (
        [sheet]
        if sheet
        else workbook.sheetnames
    )

    output = []

    for name in names:

        if name not in workbook.sheetnames:

            raise ValueError(
                f"no sheet '{name}'; "
                f"available: {workbook.sheetnames}"
            )

        output.append(
            f"[sheet: {name}]"
        )

        for row in workbook[
            name
        ].iter_rows(
            values_only=True
        ):

            if any(
                cell is not None
                for cell in row
            ):

                output.append(
                    " | ".join(
                        ""
                        if cell is None
                        else str(cell)
                        for cell in row
                    )
                )

    return (
        "\n".join(output)
        if output
        else "(empty workbook)"
    )


def write_xlsx(
    path: str,
    rows,
    sheet: str = "Sheet1",
    overwrite: bool = True,
) -> str:

    rows = _parse_rows(rows)

    target = safe_path(path)

    target.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if (
        target.exists()
        and not overwrite
    ):

        workbook = load_workbook(
            str(target)
        )

    else:

        workbook = Workbook()

        workbook.remove(
            workbook.active
        )

    worksheet = (
        workbook[sheet]
        if sheet in workbook.sheetnames
        else workbook.create_sheet(
            title=sheet
        )
    )

    for row in rows:

        worksheet.append(
            row
            if isinstance(row, list)
            else [row]
        )

    workbook.save(
        str(target)
    )

    return (
        f"wrote {len(rows)} rows "
        f"to sheet {sheet!r} "
        f"in {path}"
    )


# ============================================================
# AUTO DOCUMENT DISPATCH
# ============================================================

def read_document(
    path: str,
    page: int = 1,
    sheet: str = "",
) -> str:

    extension = Path(
        str(path or "")
    ).suffix.lower()

    if extension == ".pdf":
        return read_pdf(
            path,
            page,
        )

    if extension == ".docx":
        return read_docx(path)

    if extension == ".xlsx":
        return read_xlsx(
            path,
            sheet,
        )

    if extension in IMAGE_EXTENSIONS:
        return ocr_image(path)

    from .file_manager import read_file

    return read_file(path)


# ============================================================
# FIND DOCUMENT
# ============================================================

def find_document_path(
    needle: str,
):

    from .config import WORKSPACE_DIR

    normalized = "".join(
        c
        for c in str(needle or "").lower()
        if c.isalnum()
    )

    if not normalized:
        return None

    for path in WORKSPACE_DIR.rglob("*"):

        if not path.is_file():
            continue

        filename = "".join(
            c
            for c in path.name.lower()
            if c.isalnum()
        )

        if normalized in filename:

            return str(
                path.relative_to(
                    WORKSPACE_DIR
                )
            ).replace("\\", "/")

    return None