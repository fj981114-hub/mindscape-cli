"""
core — Mermaid mind map generation logic for mindscape-cli.

Takes structural analysis results and produces valid Mermaid mind map
Markdown.  Supports the full mind map syntax from Mermaid v10+:
https://mermaid.js.org/syntax/mindmap.html
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional

from mindscape_cli.analyzers import (
    auto_analyze,
    analyze_directory,
    analyze_text,
)


# ──────────────────────────────────────────────
#  Mind map rendering helpers
# ──────────────────────────────────────────────

def _indent(level: int) -> str:
    """Return indentation for a given nesting level."""
    return "  " * level


def _safe(text: str) -> str:
    """Escape special characters for Mermaid node labels."""
    # Mermaid mind maps use parentheses, brackets, and braces as
    # shape modifiers inside the node text, so we clean them.
    text = text.replace('"', "'")
    text = text.replace("`", "'")
    # Replace common problematic characters
    text = text.replace("[", "(").replace("]", ")")
    return text


def _build_mind_map(analysis: dict, title: str = "Mind Map") -> str:
    """Convert a structural analysis dict into a Mermaid mind map string.

    Structure of analysis dict (from analyzers):
        type: "python" | "javascript" | "text" | "directory"
        imports: list[str]
        classes: list[str]
        functions: list[str]
        class_methods: dict[str, list[str]]
        topics: list[str]
        keywords: list[str]
        sections: list[str]
        files: list[dict]
        dirs: list[str]
        ...
    """
    lines = ["mindmap"]
    lines.append(f"  root(({_safe(title)}))")

    atype = analysis.get("type", "text")

    if atype in ("python", "javascript"):
        _add_code_mind_map(lines, analysis, atype)
    elif atype == "directory":
        _add_directory_mind_map(lines, analysis)
    else:  # text / generic
        _add_text_mind_map(lines, analysis)

    return "\n".join(lines)


def _add_code_mind_map(lines: list, analysis: dict, lang: str) -> None:
    """Add code analysis nodes to the mind map."""
    # ── imports section ──
    imports = analysis.get("imports", [])
    if imports:
        lines.append(f"{_indent(1)}[Imports]")
        for imp in imports[:30]:  # limit to 30 to avoid huge maps
            lines.append(f"{_indent(2)}[{_safe(imp)}]")
        if len(imports) > 30:
            lines.append(f"{_indent(2)}[... and {len(imports) - 30} more]")

    # ── classes section ──
    classes = analysis.get("classes", [])
    if classes:
        lines.append(f"{_indent(1)}[Classes]")
        for cls in classes:
            lines.append(f"{_indent(2)}({_safe(cls)})")
            methods = analysis.get("class_methods", {}).get(cls, [])
            for method in methods:
                lines.append(f"{_indent(3)}[{_safe(method)}()]")

    # ── functions section ──
    functions = analysis.get("functions", [])
    if functions:
        # Filter out class methods already shown under classes
        all_methods = set()
        for mlist in analysis.get("class_methods", {}).values():
            all_methods.update(mlist)
        top_level_funcs = [f for f in functions if f not in all_methods]
        if top_level_funcs:
            lines.append(f"{_indent(1)}[Functions]")
            for func in top_level_funcs[:25]:
                lines.append(f"{_indent(2)}({_safe(func)}())")

    # ── exports (JS/TS only) ──
    exports = analysis.get("exports", [])
    if exports:
        lines.append(f"{_indent(1)}[Exports]")
        for exp in exports[:15]:
            lines.append(f"{_indent(2)}[{_safe(exp)}]")


def _add_directory_mind_map(lines: list, analysis: dict) -> None:
    """Add directory tree nodes to the mind map."""
    root = analysis.get("root", ".")
    lines.append(f"{_indent(1)}[{_safe(os.path.basename(root))}]")

    # Build a tree from file/dir lists
    dirs = analysis.get("dirs", [])
    files = analysis.get("files", [])

    # Group files by their parent directory
    file_tree = {}
    for f in files:
        parent = os.path.dirname(f["path"])
        file_tree.setdefault(parent, []).append(os.path.basename(f["path"]))

    # Show top-level dirs
    top_dirs = sorted([d for d in dirs if "/" not in d and d != "."])
    for d in top_dirs[:20]:
        lines.append(f"{_indent(2)}({_safe(d)})")
    if len(top_dirs) > 20:
        lines.append(f"{_indent(2)}[... and {len(top_dirs) - 20} more dirs]")

    # Show top-level files
    top_files = sorted(file_tree.get("", []))
    if top_files:
        lines.append(f"{_indent(2)}[Files]")
        for fname in top_files[:25]:
            lines.append(f"{_indent(3)}[{_safe(fname)}]")


def _add_text_mind_map(lines: list, analysis: dict) -> None:
    """Add text analysis nodes to the mind map."""
    # ── sections ──
    sections = analysis.get("sections", [])
    if sections:
        lines.append(f"{_indent(1)}[Sections]")
        for sec in sections[:20]:
            lines.append(f"{_indent(2)}({_safe(sec)})")

    # ── topics ──
    topics = analysis.get("topics", [])
    if topics:
        lines.append(f"{_indent(1)}[Topics]")
        for topic in topics[:15]:
            lines.append(f"{_indent(2)}[{_safe(topic)}]")

    # ── keywords ──
    keywords = analysis.get("keywords", [])
    if keywords:
        lines.append(f"{_indent(1)}[Keywords]")
        for kw in keywords[:20]:
            lines.append(f"{_indent(2)}({_safe(kw)})")

    # ── stats ──
    stats_parts = []
    lc = analysis.get("line_count", 0)
    wc = analysis.get("word_count", 0)
    if lc:
        stats_parts.append(f"{lc} lines")
    if wc:
        stats_parts.append(f"{wc} words")
    if stats_parts:
        lines.append(f"{_indent(1)}[Stats]")
        for stat in stats_parts:
            lines.append(f"{_indent(2)}[{stat}]")


# ──────────────────────────────────────────────
#  File / pipe input handling
# ──────────────────────────────────────────────

def read_input(paths: list[str]) -> list[tuple[str, str, str]]:
    """Read input from files or directories.

    Returns a list of (filepath, filename, content) tuples.
    If a path is a directory, it scans recursively for readable files.
    """
    results = []
    for path in paths:
        p = Path(path)
        if p.is_dir():
            for fpath in sorted(p.rglob("*")):
                if fpath.is_file():
                    try:
                        content = fpath.read_text(encoding="utf-8", errors="replace")
                        results.append((str(fpath), fpath.name, content))
                    except Exception:
                        pass  # skip binary files
        elif p.is_file():
            try:
                content = p.read_text(encoding="utf-8", errors="replace")
                results.append((str(p), p.name, content))
            except Exception as e:
                print(f"Warning: cannot read {path}: {e}", file=sys.stderr)
    return results


def read_stdin() -> str:
    """Read piped input from stdin."""
    if not sys.stdin.isatty():
        return sys.stdin.read()
    return ""


# ──────────────────────────────────────────────
#  Mermaid → PNG rendering (optional)
# ──────────────────────────────────────────────

def render_to_png(mermaid_source: str, output_path: str) -> bool:
    """Render a Mermaid mind map to PNG using mermaid-cli (mmdc).

    Returns True on success, False on failure.
    """
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".mmd", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(mermaid_source)
            tmp_path = tmp.name

        result = subprocess.run(
            ["mmdc", "-i", tmp_path, "-o", output_path, "-b", "white"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        os.unlink(tmp_path)

        if result.returncode != 0:
            print(f"mmdc error: {result.stderr}", file=sys.stderr)
            return False
        return True
    except FileNotFoundError:
        print(
            "mermaid-cli (mmdc) not found. Install with: npm install -g @mermaid-js/mermaid-cli",
            file=sys.stderr,
        )
        return False
    except Exception as e:
        print(f"Rendering error: {e}", file=sys.stderr)
        return False


# ──────────────────────────────────────────────
#  Main generation entry point
# ──────────────────────────────────────────────

def generate_mind_map(
    paths: list[str],
    title: str = "Mind Map",
    piped_text: str = "",
    output_image: Optional[str] = None,
) -> str:
    """Generate a Mermaid mind map from the given inputs.

    Args:
        paths: List of file/directory paths to analyze.
        title: Title for the mind map root node.
        piped_text: Text received from stdin pipe.
        output_image: Optional path to render a PNG image.

    Returns:
        The Mermaid mind map source string.
    """
    # Collect all input
    inputs = read_input(paths) if paths else []

    # If we have piped text, treat it as an additional input
    if piped_text:
        inputs.append(("stdin", "stdin", piped_text))

    if not inputs:
        # No input at all — return a minimal map
        return (
            f"mindmap\n"
            f"  root(({_safe(title)}))\n"
            f"    [No input provided]\n"
        )

    # Analyze each input and merge
    all_imports = []
    all_classes = []
    all_functions = []
    all_class_methods = {}
    all_topics = []
    all_keywords = []
    all_sections = []
    total_lines = 0
    total_words = 0
    detected_types = set()

    for fpath, fname, content in inputs:
        analysis = auto_analyze(content, fpath)
        detected_types.add(analysis.get("type", "text"))
        all_imports.extend(analysis.get("imports", []))
        all_classes.extend(analysis.get("classes", []))
        all_functions.extend(analysis.get("functions", []))
        all_class_methods.update(analysis.get("class_methods", {}))
        all_topics.extend(analysis.get("topics", []))
        all_keywords.extend(analysis.get("keywords", []))
        all_sections.extend(analysis.get("sections", []))
        total_lines += analysis.get("line_count", 0)
        total_words += analysis.get("word_count", 0)

    # De-duplicate while preserving order
    seen = set()
    all_imports = [x for x in all_imports if not (x in seen or seen.add(x))]
    seen.clear()
    all_classes = [x for x in all_classes if not (x in seen or seen.add(x))]
    seen.clear()
    all_functions = [x for x in all_functions if not (x in seen or seen.add(x))]
    seen.clear()
    all_topics = [x for x in all_topics if not (x in seen or seen.add(x))]
    seen.clear()
    all_keywords = [x for x in all_keywords if not (x in seen or seen.add(x))]
    seen.clear()
    all_sections = [x for x in all_sections if not (x in seen or seen.add(x))]

    # Build merged analysis
    merged = {
        "type": "+".join(sorted(detected_types)),
        "imports": all_imports,
        "classes": all_classes,
        "functions": all_functions,
        "class_methods": all_class_methods,
        "topics": all_topics,
        "keywords": all_keywords,
        "sections": all_sections,
        "line_count": total_lines,
        "word_count": total_words,
    }

    mermaid_source = _build_mind_map(merged, title)

    # Optional PNG rendering
    if output_image:
        success = render_to_png(mermaid_source, output_image)
        if success:
            print(f"Rendered mind map to: {output_image}", file=sys.stderr)

    return mermaid_source
