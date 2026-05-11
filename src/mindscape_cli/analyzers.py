"""
analyzers — Structural analysis engines for mindscape-cli.

Provides functions to analyze:
- Python source code: classes, functions, imports, methods
- JavaScript/TypeScript: classes, functions, imports, exports
- General text: topic extraction, keyword identification
- Directory trees: hierarchical structure
"""

import ast
import os
import re
from pathlib import Path
from collections import Counter


# ──────────────────────────────────────────────
#  Python source code analysis
# ──────────────────────────────────────────────

def analyze_python(source: str, filepath: str = "<string>") -> dict:
    """Parse Python source and extract structural elements.

    Returns a dict with keys: 'imports', 'classes', 'functions',
    'class_methods', 'node_count', and 'type'.
    """
    result = {
        "type": "python",
        "imports": [],
        "classes": [],
        "functions": [],
        "class_methods": {},  # class_name -> [method names]
        "node_count": 0,
    }
    try:
        tree = ast.parse(source, filename=filepath)
    except SyntaxError:
        return result

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                result["imports"].append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for alias in node.names:
                result["imports"].append(f"{module}.{alias.name}" if module else alias.name)
        elif isinstance(node, ast.ClassDef):
            result["classes"].append(node.name)
            methods = []
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    methods.append(item.name)
            result["class_methods"][node.name] = methods
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            result["functions"].append(node.name)

    result["node_count"] = (
        len(result["imports"])
        + len(result["classes"])
        + len(result["functions"])
    )
    return result


# ──────────────────────────────────────────────
#  JavaScript / TypeScript analysis
# ──────────────────────────────────────────────

JS_CLASS_RE = re.compile(r'(?:export\s+)?(?:default\s+)?class\s+(\w+)')
JS_FUNC_RE = re.compile(
    r'(?:export\s+)?(?:async\s+)?(?:function\s+(\w+))'
    r'|(?:const\s+(\w+)\s*=\s*(?:async\s*)?\(?[^)]*?\)?\s*=>)'
    r'|(?:(\w+)\s*\([^)]*\)\s*\{)'
)
JS_IMPORT_RE = re.compile(
    r'(?:import\s+(?:\{[^}]*\}|[^;{]+)\s+from\s+[\'"]([^\'"]+)[\'"])'
    r'|(?:require\([\'"]([^\'"]+)[\'"]\))'
)
JS_EXPORT_RE = re.compile(r'export\s+(?:default\s+)?(?:class|function|const|let|var)\s+(\w+)')


def analyze_javascript(source: str) -> dict:
    """Analyze JS/TS source using regex-based extraction."""
    result = {
        "type": "javascript",
        "imports": [],
        "classes": [],
        "functions": [],
        "exports": [],
        "node_count": 0,
    }

    result["classes"] = [m.group(1) for m in JS_CLASS_RE.finditer(source)]
    func_matches = JS_FUNC_RE.findall(source)
    result["functions"] = [m for group in func_matches for m in group if m]
    import_matches = JS_IMPORT_RE.findall(source)
    result["imports"] = [m for pair in import_matches for m in pair if m]
    result["exports"] = [m.group(1) for m in JS_EXPORT_RE.finditer(source)]

    result["node_count"] = (
        len(result["imports"])
        + len(result["classes"])
        + len(result["functions"])
        + len(result["exports"])
    )
    return result


# ──────────────────────────────────────────────
#  General text analysis
# ──────────────────────────────────────────────

STOP_WORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "shall", "can", "to", "of", "in", "for",
    "on", "with", "at", "by", "from", "as", "into", "through", "during",
    "before", "after", "above", "below", "between", "out", "off", "over",
    "under", "again", "further", "then", "once", "here", "there", "when",
    "where", "why", "how", "all", "each", "every", "both", "few", "more",
    "most", "other", "some", "such", "no", "nor", "not", "only", "own",
    "same", "so", "than", "too", "very", "just", "because", "but", "and",
    "or", "if", "while", "this", "that", "these", "those", "it", "its",
    "i", "me", "my", "we", "our", "you", "your", "he", "him", "his",
    "she", "her", "they", "them", "their", "what", "which", "who", "whom",
}

TOPIC_WORD_MIN_LEN = 3


def analyze_text(source: str, filename: str = "") -> dict:
    """Analyze plain text for topics and keywords.

    Uses simple frequency analysis and section detection
    (headings, bullet points, numbered lists).
    """
    result = {
        "type": "text",
        "topics": [],
        "keywords": [],
        "sections": [],
        "line_count": 0,
        "word_count": 0,
        "node_count": 0,
    }

    lines = source.splitlines()
    result["line_count"] = len(lines)

    # Section detection (Markdown headings, ##, === lines, etc.)
    heading_re = re.compile(r'^(#{1,6})\s+(.+)|^(.+)\n[=\-]+$|^(\d+\.)\s+(.+)', re.MULTILINE)
    for match in heading_re.finditer(source):
        heading = (match.group(2) or match.group(3) or match.group(5) or "").strip()
        if heading:
            result["sections"].append(heading)

    # Topic extraction: find capitalized multi-word phrases
    topic_re = re.compile(r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)')
    topic_counts = Counter()
    for m in topic_re.finditer(source):
        phrase = m.group(1).strip()
        if len(phrase.split()) >= 2:
            topic_counts[phrase] += 1
    result["topics"] = [t for t, _ in topic_counts.most_common(15)]

    # Keyword extraction: significant words by frequency
    words = re.findall(r'[a-zA-Z][a-zA-Z\-]{2,}', source.lower())
    meaningful = [w for w in words if w not in STOP_WORDS and len(w) >= TOPIC_WORD_MIN_LEN]
    word_counts = Counter(meaningful)
    result["keywords"] = [w for w, _ in word_counts.most_common(20)]
    result["word_count"] = len(words)
    result["node_count"] = len(result["sections"]) + len(result["topics"])
    return result


# ──────────────────────────────────────────────
#  Directory tree analysis
# ──────────────────────────────────────────────

def analyze_directory(dirpath: str, max_depth: int = 4) -> dict:
    """Walk a directory tree and return its structure."""
    base = Path(dirpath)
    if not base.is_dir():
        return {"type": "directory", "error": f"Not a directory: {dirpath}"}

    result = {
        "type": "directory",
        "root": str(base.resolve()),
        "files": [],
        "dirs": [],
        "total_size": 0,
        "node_count": 0,
    }

    for root, dirs, files in os.walk(str(base)):
        rel = Path(root).relative_to(base)
        depth = len(rel.parts)
        if depth > max_depth:
            continue
        for f in sorted(files):
            fp = Path(root) / f
            try:
                size = fp.stat().st_size
            except OSError:
                size = 0
            result["files"].append({
                "path": str(Path(rel) / f) if str(rel) != "." else f,
                "size": size,
            })
            result["total_size"] += size
        for d in sorted(dirs):
            result["dirs"].append(str(Path(rel) / d) if str(rel) != "." else d)

    result["node_count"] = len(result["files"]) + len(result["dirs"])
    return result


# ──────────────────────────────────────────────
#  Auto-detect source type
# ──────────────────────────────────────────────

EXTENSION_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "javascript",
    ".tsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".txt": "text",
    ".md": "text",
    ".rst": "text",
    ".json": "text",
    ".yaml": "text",
    ".yml": "text",
    ".toml": "text",
    ".cfg": "text",
    ".ini": "text",
    ".csv": "text",
    ".html": "text",
    ".css": "text",
    ".xml": "text",
}


def auto_analyze(source: str, filepath: str = "") -> dict:
    """Auto-detect the file type and run the appropriate analyzer."""
    ext = Path(filepath).suffix.lower()
    if ext == ".py":
        return analyze_python(source, filepath)
    elif ext in (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"):
        return analyze_javascript(source)
    else:
        return analyze_text(source, filepath)
