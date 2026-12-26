"""Smoke test — pagine dashboard compilano senza errori di sintassi.

Pattern standard Lab (opere-pubbliche, dichiarazioni-italia, terzo-settore):
py_compile sulle pagine. Nessun import di streamlit, nessun PYTHONPATH.
"""

from __future__ import annotations

import ast
import py_compile
from pathlib import Path

import pytest

pytestmark = pytest.mark.smoke

PAGES_DIR = Path(__file__).resolve().parent.parent / "pages"


@pytest.mark.parametrize(
    "page",
    sorted(PAGES_DIR.glob("*.py")),
    ids=lambda p: p.stem,
)
def test_page_compiles(page: Path) -> None:
    """Ogni pagina deve compilarsi senza errori di sintassi."""
    py_compile.compile(str(page), doraise=True)


SOURCES = Path(__file__).resolve().parent.parent / "sources.py"


def _module_bindings(path: Path) -> set[str]:
    names: set[str] = set()

    def visit(stmts: list[ast.stmt]) -> None:
        for node in stmts:
            if isinstance(node, ast.Import):
                names.update(alias.asname or alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.update(
                    alias.asname or alias.name for alias in node.names if alias.name != "*"
                )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        names.add(target.id)
                    elif isinstance(target, (ast.Tuple, ast.List)):
                        names.update(
                            elt.id for elt in target.elts if isinstance(elt, ast.Name)
                        )
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
            elif isinstance(node, ast.If):
                visit(node.body)
                visit(node.orelse)
            elif isinstance(node, ast.Try):
                visit(node.body)
                visit(node.orelse)
                visit(node.finalbody)
                for handler in node.handlers:
                    visit(handler.body)
            elif isinstance(node, (ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith)):
                visit(node.body)

    tree = ast.parse(path.read_text(encoding="utf-8"))
    visit(tree.body)
    return names


@pytest.mark.policy
def test_pages_import_sources_names_defined() -> None:
    """Ogni nome importato da ``sources`` nelle pagine deve esistere in sources.py."""
    available = _module_bindings(SOURCES)
    sources_files = sorted(PAGES_DIR.glob("*.py"))
    app = PAGES_DIR.parent / "app.py"
    if app.is_file():
        sources_files.append(app)
    missing: list[str] = []
    for page in sources_files:
        tree = ast.parse(page.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module in ("sources", "dashboard.sources"):
                for alias in node.names:
                    if alias.name != "*" and alias.name not in available:
                        missing.append(f"{page.name}: {alias.name}")
    assert not missing, f"nomi importati da sources mancanti: {missing}"
