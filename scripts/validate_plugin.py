#!/usr/bin/env python3
"""Validate the repository's Agent Plugin manifest and skill metadata."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_FIELDS = {
    "$schema",
    "name",
    "version",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "extensions",
}


def fail(message: str) -> None:
    raise ValueError(message)


def validate_manifest() -> str:
    manifest_path = ROOT / "plugin.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    unexpected = set(manifest) - ALLOWED_FIELDS
    if unexpected:
        fail(f"plugin.json contém campos não reconhecidos: {', '.join(sorted(unexpected))}")
    for field in ("name", "version", "description"):
        if not isinstance(manifest.get(field), str) or not manifest[field].strip():
            fail(f"plugin.json precisa de um campo {field!r} válido")
    name = manifest["name"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        fail("o nome do plugin deve usar letras minúsculas, números e hífens")
    if not re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"]):
        fail("a versão deve seguir o formato semântico X.Y.Z")
    expected_schema = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
    if manifest.get("$schema") != expected_schema:
        fail("o schema do plugin não corresponde à versão 1.0.0")
    return name


def validate_skill(name: str) -> None:
    skill_path = ROOT / "skills" / name / "SKILL.md"
    if not skill_path.is_file():
        fail(f"skill ausente: {skill_path.relative_to(ROOT)}")
    content = skill_path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", content, re.DOTALL)
    if not match:
        fail("SKILL.md precisa de frontmatter YAML")
    frontmatter = match.group(1)
    if not re.search(rf"^name:\s*{re.escape(name)}\s*$", frontmatter, re.MULTILINE):
        fail("o nome da skill deve corresponder ao nome do plugin")
    description = re.search(r"^description:\s*(.+)$", frontmatter, re.MULTILINE)
    if not description or len(description.group(1).strip()) < 40:
        fail("a descrição da skill precisa explicar seu uso")


def main() -> int:
    try:
        name = validate_manifest()
        validate_skill(name)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"erro: {error}", file=sys.stderr)
        return 1
    print("plugin válido")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
