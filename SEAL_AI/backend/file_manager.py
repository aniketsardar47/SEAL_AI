from __future__ import annotations

import os
import re
import shutil
import shlex
import zipfile
from html import escape
from pathlib import Path

from .config import (
    ALLOWED_ROOTS,
    WORKSPACE_DIR,
    UPLOAD_DIR,
    MAX_FILE_CHARS,
    TEXT_EXTENSIONS,
    TERMINAL_TIMEOUT_SECONDS,
)


# ============================================================
# SECURITY
# ============================================================

DANGEROUS = re.compile(
    r"\b("
    r"format|diskpart|shutdown|reboot|"
    r"reg\s+delete|cipher\s+/w|"
    r"del\s+/s\s+/q|rm\s+-rf\s+/|"
    r"sudo|powershell\s+-enc"
    r")\b",
    re.IGNORECASE,
)


# Only safe file/folder operations are allowed.
FILE_COMMANDS = {
    "dir",
    "ls",
    "pwd",
    "cd",
    "tree",
    "mkdir",
    "md",
    "touch",
    "type",
    "cat",
    "copy",
    "cp",
    "move",
    "mv",
    "ren",
    "rename",
    "del",
    "rm",
    "rmdir",
}


# ============================================================
# PATH SECURITY
# ============================================================

def _within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _allowed(path: Path) -> bool:
    return any(_within(path, root) for root in ALLOWED_ROOTS)


def safe_path(path: str, base: Path | None = None) -> Path:
    """
    Resolve a path and make sure it remains inside one of
    SEAL's allowed roots.
    """

    raw = str(path or "").strip().strip('"').strip("'")

    if not raw:
        raise ValueError("Path is empty.")

    p = Path(
        os.path.expandvars(
            os.path.expanduser(raw)
        )
    )

    if not p.is_absolute():
        p = (base or WORKSPACE_DIR) / p

    p = p.resolve()

    if not _allowed(p):
        raise ValueError(
            "Path is outside SEAL's allowed local folders."
        )

    return p


# ============================================================
# BASIC FILE OPERATIONS
# ============================================================

def list_files(path: str | None = None):
    """
    Recursively list files inside the selected directory.
    """

    root = (
        safe_path(path, WORKSPACE_DIR)
        if path
        else WORKSPACE_DIR
    )

    if not root.exists():
        return []

    return sorted(
        str(p.relative_to(root)).replace("\\", "/")
        for p in root.rglob("*")
        if p.is_file()
    )


def read_file(path: str) -> str:
    p = safe_path(path)

    if not p.is_file():
        raise FileNotFoundError(path)

    content = p.read_text(
        encoding="utf-8",
        errors="replace",
    )

    if len(content) > MAX_FILE_CHARS:
        return (
            content[:MAX_FILE_CHARS]
            + "\n…[truncated]"
        )

    return content


def write_file(
    path: str,
    content: str,
    overwrite: bool = True,
):
    p = safe_path(path)

    if p.exists() and not overwrite:
        raise FileExistsError(path)

    p.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    p.write_text(
        str(content),
        encoding="utf-8",
    )

    return str(p)


def create_file(path: str):
    p = safe_path(path)

    if p.exists():
        raise FileExistsError(path)

    p.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    p.touch()

    return str(p)


def make_directory(path: str):
    p = safe_path(path)

    p.mkdir(
        parents=True,
        exist_ok=True,
    )

    return str(p)


# ============================================================
# DELETE
# ============================================================

def delete_path(path: str):
    p = safe_path(path)

    if p == WORKSPACE_DIR:
        raise ValueError(
            "Refusing to delete workspace root."
        )

    if p.is_dir():
        shutil.rmtree(p)

    elif p.is_file():
        p.unlink()

    else:
        raise FileNotFoundError(path)

    return str(p)


# ============================================================
# MOVE / COPY
# ============================================================

def move_path(old: str, new: str):
    source = safe_path(old)
    destination = safe_path(new)

    if not source.exists():
        raise FileNotFoundError(old)

    if destination.exists():
        raise FileExistsError(new)

    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    shutil.move(
        str(source),
        str(destination),
    )

    return str(destination)


def copy_path(old: str, new: str):
    source = safe_path(old)
    destination = safe_path(new)

    if not source.exists():
        raise FileNotFoundError(old)

    if destination.exists():
        raise FileExistsError(new)

    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if source.is_dir():
        shutil.copytree(
            source,
            destination,
        )
    else:
        shutil.copy2(
            source,
            destination,
        )

    return str(destination)


# ============================================================
# SEARCH
# ============================================================

def search_files(
    query: str,
    root: str | None = None,
):
    q = str(query or "").lower().strip()

    if not q:
        raise ValueError(
            "Search query cannot be empty."
        )

    base = (
        safe_path(root)
        if root
        else WORKSPACE_DIR
    )

    hits = []

    for p in base.rglob("*"):

        if not p.is_file():
            continue

        if p.suffix.lower() not in TEXT_EXTENSIONS:
            continue

        try:
            content = p.read_text(
                encoding="utf-8",
                errors="replace",
            )
        except OSError:
            continue

        low = content.lower()

        position = low.find(q)

        if q in str(p).lower() or position >= 0:

            start = max(
                0,
                position - 160,
            )

            snippet = content[
                start:start + 700
            ]

            hits.append(
                {
                    "path": str(p),
                    "snippet": snippet,
                }
            )

        if len(hits) >= 30:
            break

    return hits


# ============================================================
# SAFE TERMINAL
# ============================================================

def execute_terminal(
    command: str,
    cwd: str | None = None,
):
    """
    Execute only safe file/folder commands.

    This intentionally does NOT provide arbitrary shell execution.
    """

    cmd = str(command or "").strip()

    if not cmd:
        raise ValueError(
            "Terminal command is empty."
        )

    if DANGEROUS.search(cmd):
        raise PermissionError(
            "This terminal command is blocked "
            "by SEAL safety rules."
        )

    parts = shlex.split(
        cmd,
        posix=False,
    )

    if not parts:
        raise ValueError(
            "Terminal command is empty."
        )

    executable = Path(
        parts[0]
    ).name.lower()

    if executable not in FILE_COMMANDS:
        raise PermissionError(
            "Only file/folder terminal "
            "commands are allowed."
        )

    args = [
        x.strip('"')
        for x in parts[1:]
    ]

    work = (
        safe_path(cwd)
        if cwd
        else WORKSPACE_DIR
    )

    # -----------------------------
    # pwd
    # -----------------------------

    if executable == "pwd":

        return {
            "command": cmd,
            "cwd": str(work),
            "returncode": 0,
            "stdout": str(work) + "\n",
            "stderr": "",
        }

    # -----------------------------
    # cd
    # -----------------------------

    if executable == "cd":

        target = (
            safe_path(
                args[0],
                work,
            )
            if args
            else work
        )

        if not target.is_dir():
            raise NotADirectoryError(
                args[0]
                if args
                else str(work)
            )

        return {
            "command": cmd,
            "cwd": str(target),
            "returncode": 0,
            "stdout": str(target) + "\n",
            "stderr": "",
        }

    # -----------------------------
    # dir / ls
    # -----------------------------

    if executable in {"dir", "ls"}:

        target = (
            safe_path(
                args[0],
                work,
            )
            if args
            else work
        )

        if not target.is_dir():
            raise NotADirectoryError(
                str(target)
            )

        rows = []

        for item in sorted(
            target.iterdir(),
            key=lambda x: (
                not x.is_dir(),
                x.name.lower(),
            ),
        ):
            prefix = (
                "📁 "
                if item.is_dir()
                else "📄 "
            )

            rows.append(
                prefix + item.name
            )

        return {
            "command": cmd,
            "cwd": str(work),
            "returncode": 0,
            "stdout": "\n".join(rows) + "\n",
            "stderr": "",
        }

    # -----------------------------
    # tree
    # -----------------------------

    if executable == "tree":

        target = (
            safe_path(
                args[0],
                work,
            )
            if args
            else work
        )

        rows = [str(target)]

        for item in sorted(
            target.rglob("*"),
            key=lambda x: str(x).lower(),
        ):

            prefix = (
                "📁 "
                if item.is_dir()
                else "📄 "
            )

            rows.append(
                "  "
                + prefix
                + str(
                    item.relative_to(target)
                )
            )

        return {
            "command": cmd,
            "cwd": str(work),
            "returncode": 0,
            "stdout": "\n".join(rows) + "\n",
            "stderr": "",
        }

    # -----------------------------
    # mkdir
    # -----------------------------

    if executable in {"mkdir", "md"}:

        if not args:
            raise ValueError(
                "mkdir needs a path"
            )

        return {
            "command": cmd,
            "cwd": str(work),
            "returncode": 0,
            "stdout": (
                make_directory(args[0])
                + "\n"
            ),
            "stderr": "",
        }

    # -----------------------------
    # touch
    # -----------------------------

    if executable == "touch":

        if not args:
            raise ValueError(
                "touch needs a path"
            )

        return {
            "command": cmd,
            "cwd": str(work),
            "returncode": 0,
            "stdout": (
                create_file(args[0])
                + "\n"
            ),
            "stderr": "",
        }

    # -----------------------------
    # type / cat
    # -----------------------------

    if executable in {"type", "cat"}:

        if not args:
            raise ValueError(
                "type/cat needs a file"
            )

        return {
            "command": cmd,
            "cwd": str(work),
            "returncode": 0,
            "stdout": (
                read_file(args[0])
                + "\n"
            ),
            "stderr": "",
        }

    # -----------------------------
    # delete
    # -----------------------------

    if executable in {
        "del",
        "rm",
        "rmdir",
    }:

        if not args:
            raise ValueError(
                "delete needs a path"
            )

        return {
            "command": cmd,
            "cwd": str(work),
            "returncode": 0,
            "stdout": (
                delete_path(args[0])
                + "\n"
            ),
            "stderr": "",
        }

    # -----------------------------
    # copy
    # -----------------------------

    if executable in {
        "copy",
        "cp",
    }:

        if len(args) < 2:
            raise ValueError(
                "copy needs source and destination"
            )

        return {
            "command": cmd,
            "cwd": str(work),
            "returncode": 0,
            "stdout": (
                copy_path(
                    args[0],
                    args[1],
                )
                + "\n"
            ),
            "stderr": "",
        }

    # -----------------------------
    # move / rename
    # -----------------------------

    if executable in {
        "move",
        "mv",
        "ren",
        "rename",
    }:

        if len(args) < 2:
            raise ValueError(
                "move/rename needs source and destination"
            )

        return {
            "command": cmd,
            "cwd": str(work),
            "returncode": 0,
            "stdout": (
                move_path(
                    args[0],
                    args[1],
                )
                + "\n"
            ),
            "stderr": "",
        }

    raise ValueError(
        f"Invalid arguments for {executable}."
    )


# ============================================================
# UPLOADS
# ============================================================

def save_upload(
    filename: str,
    data: bytes,
):
    name = Path(
        filename
    ).name

    if not name:
        raise ValueError(
            "Invalid upload filename."
        )

    p = UPLOAD_DIR / name

    p.write_bytes(data)

    return str(p)


def create_excel_file(path: str, columns: list[str], overwrite: bool = True):
    """Create an XLSX workbook with the supplied column headers."""
    target = safe_path(path)
    if target.suffix.lower() != '.xlsx':
        target = target.with_suffix('.xlsx')
    if target.exists() and not overwrite:
        raise FileExistsError(str(target))
    target.parent.mkdir(parents=True, exist_ok=True)
    headers = [str(column).strip() for column in columns if str(column).strip()]
    if not headers:
        raise ValueError('Excel file needs at least one column name.')

    cells = []
    for index, value in enumerate(headers, start=1):
        column = ''
        number = index
        while number:
            number, remainder = divmod(number - 1, 26)
            column = chr(65 + remainder) + column
        cells.append(
            f'<c r="{column}1" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
        )
    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData><row r="1">{"".join(cells)}</row></sheetData></worksheet>'
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '</Types>'
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '</Relationships>'
    )
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml', content_types)
        archive.writestr('_rels/.rels', root_rels)
        archive.writestr('xl/workbook.xml', workbook_xml)
        archive.writestr('xl/_rels/workbook.xml.rels', workbook_rels)
        archive.writestr('xl/worksheets/sheet1.xml', sheet_xml)
    return str(target)


def create_word_file(path: str, content: str, overwrite: bool = True):
    """Create a minimal DOCX file without requiring a model or external package."""
    target = safe_path(path)
    if target.suffix.lower() != '.docx':
        target = target.with_suffix('.docx')
    if target.exists() and not overwrite:
        raise FileExistsError(str(target))
    target.parent.mkdir(parents=True, exist_ok=True)
    paragraphs = [part.strip() for part in str(content or '').splitlines() if part.strip()]
    if not paragraphs:
        paragraphs = ['']
    body = ''.join(
        f'<w:p><w:r><w:t xml:space="preserve">{escape(paragraph)}</w:t></w:r></w:p>'
        for paragraph in paragraphs
    )
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{body}<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/>'
        '</w:sectPr></w:body></w:document>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '</Types>'
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>'
    )
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml', content_types)
        archive.writestr('_rels/.rels', root_rels)
        archive.writestr('word/document.xml', document_xml)
    return str(target)


def append_word_file(path: str, content: str):
    """Append paragraphs to an existing DOCX without replacing its contents."""
    target = safe_path(path)
    if not target.is_file():
        raise FileNotFoundError(path)
    paragraphs = [part.strip() for part in str(content or '').splitlines() if part.strip()]
    if not paragraphs:
        raise ValueError('Word append content cannot be empty.')
    with zipfile.ZipFile(target, 'r') as source:
        entries = {name: source.read(name) for name in source.namelist()}
    document = entries.get('word/document.xml')
    if not document:
        raise ValueError('The Word file does not contain a document.xml part.')
    xml = document.decode('utf-8')
    insertion = ''.join(
        f'<w:p><w:r><w:t xml:space="preserve">{escape(paragraph)}</w:t></w:r></w:p>'
        for paragraph in paragraphs
    )
    marker = '<w:sectPr'
    position = xml.find(marker)
    if position < 0:
        raise ValueError('The Word file has no writable document body.')
    xml = xml[:position] + insertion + xml[position:]
    temporary = target.with_name(target.name + '.tmp')
    with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED) as destination:
        for name, data in entries.items():
            destination.writestr(name, xml.encode('utf-8') if name == 'word/document.xml' else data)
    os.replace(temporary, target)
    return str(target)