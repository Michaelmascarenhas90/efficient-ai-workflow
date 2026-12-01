from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "efficient-ai-workflow" / "scripts" / "pdf_to_clean_text.py"
SPEC = importlib.util.spec_from_file_location("pdf_to_clean_text", SCRIPT)
assert SPEC and SPEC.loader
PDF = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = PDF
SPEC.loader.exec_module(PDF)


def escape_pdf_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def create_pdf(path: Path, pages: list[list[str]]) -> None:
    objects: list[bytes] = []

    def add(content: str) -> int:
        objects.append(content.encode("ascii"))
        return len(objects)

    catalog = add("<< /Type /Catalog /Pages 2 0 R >>")
    assert catalog == 1
    objects.append(b"")
    font = add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids = []
    for lines in pages:
        commands = ["BT", "/F1 12 Tf", "72 750 Td"]
        for index, line in enumerate(lines):
            if index:
                commands.append("0 -22 Td")
            commands.append(f"({escape_pdf_text(line)}) Tj")
        commands.append("ET")
        stream = "\n".join(commands)
        content_id = add(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        page_id = add(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font} 0 R >> >> /Contents {content_id} 0 R >>"
        )
        page_ids.append(page_id)
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")

    data = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{number} 0 obj\n".encode("ascii"))
        data.extend(obj)
        data.extend(b"\nendobj\n")
    xref = len(data)
    data.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    data.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        data.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    data.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii")
    )
    path.write_bytes(data)


class CleanTextTests(unittest.TestCase):
    def test_removes_repeated_margins_and_joins_hyphenation(self) -> None:
        raw = "\f".join(
            [
                "RELATORIO MENSAL\nEste documento apresenta uma informa-\ncao importante para toda a equipe.\nPagina 1/3",
                "RELATORIO MENSAL\nO segundo trecho registra resultados relevantes para o periodo avaliado.\nPagina 2/3",
                "RELATORIO MENSAL\nO terceiro trecho encerra o relatorio com observacoes e proximos passos.\nPagina 3/3",
            ]
        )
        cleaned = PDF.clean_text(raw)
        self.assertNotIn("RELATORIO MENSAL", cleaned)
        self.assertNotIn("Pagina", cleaned)
        self.assertIn("informacao importante", cleaned)
        self.assertIn("terceiro trecho", cleaned)

    def test_readability_requires_enough_real_text(self) -> None:
        self.assertFalse(PDF.readable("curto"))
        self.assertFalse(PDF.readable("1" * 100))
        self.assertTrue(PDF.readable("Texto legivel e suficiente para validar a extracao. " * 3))


class CommandTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("pdftotext"), "pdftotext não está instalado")
    def test_converts_valid_pdf_and_restricts_output_permissions(self) -> None:
        pages = [
            [
                "RELATORIO DE TESTE",
                "Este documento contem texto suficiente para comprovar a extracao limpa e consistente.",
                "Pagina 1/3",
            ],
            [
                "RELATORIO DE TESTE",
                "A segunda pagina acrescenta detalhes relevantes e amplia o conteudo que sera validado.",
                "Pagina 2/3",
            ],
            [
                "RELATORIO DE TESTE",
                "A terceira pagina confirma o resultado esperado e conclui o documento usado no teste.",
                "Pagina 3/3",
            ],
        ]
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "sample.pdf"
            target = Path(directory) / "sample.txt"
            create_pdf(source, pages)
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), str(source), "--output", str(target), "--ocr", "never"],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            text = target.read_text(encoding="utf-8")
            self.assertIn("segunda pagina", text)
            self.assertNotIn("RELATORIO DE TESTE", text)
            self.assertEqual(os.stat(target).st_mode & 0o777, 0o600)

    def test_rejects_non_pdf_input(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "invalid.pdf"
            target = Path(directory) / "invalid.txt"
            source.write_text("não é um PDF", encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), str(source), "--output", str(target)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(completed.returncode, 2)
            self.assertIn("assinatura PDF válida", completed.stderr)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
