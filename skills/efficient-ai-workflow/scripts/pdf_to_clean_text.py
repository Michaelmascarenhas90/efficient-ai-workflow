#!/usr/bin/env python3
"""Extract readable, normalized text from text-based or scanned PDF files."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path

MAX_FILE_BYTES = 500 * 1024 * 1024


class ConversionError(RuntimeError):
    """Raised when a PDF cannot be converted safely."""


def command(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise ConversionError(f"dependência ausente: {name}")
    return path


def run(args: list[str]) -> str:
    completed = subprocess.run(
        args,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
    )
    if completed.returncode:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise ConversionError(f"comando falhou ({Path(args[0]).name}): {detail}")
    return completed.stdout


def validate_pdf(path: Path) -> None:
    if not path.is_file():
        raise ConversionError(f"arquivo não encontrado: {path}")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ConversionError("o PDF excede o limite de 500 MB")
    with path.open("rb") as stream:
        if stream.read(5) != b"%PDF-":
            raise ConversionError("o arquivo informado não possui uma assinatura PDF válida")


def page_count(path: Path) -> int | None:
    pdfinfo = shutil.which("pdfinfo")
    if not pdfinfo:
        return None
    output = run([pdfinfo, str(path)])
    match = re.search(r"^Pages:\s*(\d+)\s*$", output, re.MULTILINE)
    return int(match.group(1)) if match else None


def normalize_line(line: str) -> str:
    line = unicodedata.normalize("NFKC", line)
    line = line.replace("\u00a0", " ")
    return re.sub(r"[ \t]+", " ", line).strip()


def repeated_margins(pages: list[list[str]]) -> set[str]:
    if len(pages) < 3:
        return set()
    candidates: Counter[str] = Counter()
    for lines in pages:
        edge = lines[:3] + lines[-3:]
        seen = set()
        for line in edge:
            key = re.sub(r"\d+", "#", line.casefold())
            if key and len(key) <= 160 and key not in seen:
                candidates[key] += 1
                seen.add(key)
    threshold = max(3, (len(pages) * 2 + 2) // 3)
    return {line for line, count in candidates.items() if count >= threshold}


def join_paragraphs(lines: list[str]) -> list[str]:
    paragraphs: list[str] = []
    current = ""
    for line in lines:
        if not line:
            if current:
                paragraphs.append(current)
                current = ""
            continue
        if current.endswith("-") and line[:1].islower():
            current = current[:-1] + line
        elif current:
            current += " " + line
        else:
            current = line
    if current:
        paragraphs.append(current)
    return paragraphs


def clean_text(raw: str) -> str:
    raw_pages = raw.replace("\r\n", "\n").replace("\r", "\n").split("\f")
    pages: list[list[str]] = []
    for page in raw_pages:
        lines = [normalize_line(line) for line in page.splitlines()]
        while lines and not lines[0]:
            lines.pop(0)
        while lines and not lines[-1]:
            lines.pop()
        if lines:
            pages.append(lines)

    margins = repeated_margins(pages)
    cleaned_pages: list[str] = []
    for lines in pages:
        body = [
            line
            for line in lines
            if re.sub(r"\d+", "#", line.casefold()) not in margins
        ]
        body = [line for line in body if not re.fullmatch(r"(?:p[aá]gina\s*)?\d+(?:\s*/\s*\d+)?", line, re.I)]
        paragraphs = join_paragraphs(body)
        if paragraphs:
            cleaned_pages.append("\n\n".join(paragraphs))

    text = "\n\n".join(cleaned_pages).strip()
    return re.sub(r"\n{3,}", "\n\n", text) + ("\n" if text else "")


def readable(text: str) -> bool:
    visible = [character for character in text if not character.isspace()]
    if len(visible) < 80:
        return False
    letters = sum(character.isalpha() for character in visible)
    return letters / len(visible) >= 0.25


def native_extract(path: Path) -> str:
    return run([command("pdftotext"), "-layout", "-enc", "UTF-8", str(path), "-"])


def available_ocr_language(preferred: str | None) -> str:
    output = run([command("tesseract"), "--list-langs"])
    languages = set(output.splitlines()[1:])
    if preferred:
        requested = preferred.split("+")
        missing = [language for language in requested if language not in languages]
        if missing:
            raise ConversionError(f"idioma(s) do Tesseract indisponível(is): {', '.join(missing)}")
        return preferred
    if {"por", "eng"}.issubset(languages):
        return "por+eng"
    if "por" in languages:
        return "por"
    if "eng" in languages:
        return "eng"
    if languages:
        return sorted(languages)[0]
    raise ConversionError("o Tesseract não possui idiomas instalados")


def ocr_extract(path: Path, language: str | None) -> str:
    pdftoppm = command("pdftoppm")
    tesseract = command("tesseract")
    selected_language = available_ocr_language(language)
    with tempfile.TemporaryDirectory(prefix="pdf-clean-") as directory:
        prefix = str(Path(directory) / "page")
        run([pdftoppm, "-jpeg", "-r", "300", str(path), prefix])
        images = sorted(Path(directory).glob("page-*.jpg"))
        if not images:
            raise ConversionError("o PDF não produziu páginas para OCR")
        pages = []
        for image in images:
            pages.append(run([tesseract, str(image), "stdout", "-l", selected_language, "--psm", "3"]))
        return "\f".join(pages)


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def convert(args: argparse.Namespace) -> dict[str, object]:
    source = args.input.resolve()
    target = args.output.resolve()
    validate_pdf(source)

    pages = page_count(source)
    if pages is not None and pages > args.max_pages:
        raise ConversionError(f"o PDF possui {pages} páginas; o limite configurado é {args.max_pages}")

    method = "text-layer"
    text = ""
    if args.ocr != "always":
        text = clean_text(native_extract(source))

    if args.ocr == "always" or not readable(text):
        if args.ocr == "never":
            raise ConversionError("a camada de texto não produziu conteúdo legível e o OCR está desativado")
        method = "ocr"
        text = clean_text(ocr_extract(source, args.ocr_language))

    if not readable(text):
        raise ConversionError("não foi possível extrair texto legível do PDF")

    atomic_write(target, text)
    return {
        "input": str(source),
        "output": str(target),
        "method": method,
        "pages": pages,
        "characters": len(text),
    }


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("input", type=Path, help="arquivo PDF de origem")
    result.add_argument("--output", type=Path, required=True, help="arquivo TXT de destino")
    result.add_argument("--max-pages", type=int, default=100, help="limite de páginas (padrão: 100)")
    result.add_argument("--ocr", choices=("auto", "never", "always"), default="auto")
    result.add_argument("--ocr-language", help="idioma do Tesseract, por exemplo por+eng")
    return result


def main() -> int:
    args = parser().parse_args()
    if args.max_pages < 1:
        print("erro: --max-pages deve ser maior que zero", file=sys.stderr)
        return 2
    try:
        report = convert(args)
    except ConversionError as error:
        print(f"erro: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
