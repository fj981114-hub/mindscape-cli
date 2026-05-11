"""
cli — Command-line interface for mindscape-cli.

Usage:
    mindscape <file_or_dir>... [options]
    cat source.py | mindscape [options]
"""

import sys
import argparse

from mindscape_cli import __version__
from mindscape_cli.core import generate_mind_map, render_to_png, read_stdin


def build_parser() -> argparse.ArgumentParser:
    """Build and return the argument parser."""
    parser = argparse.ArgumentParser(
        prog="mindscape",
        description="Turn any input (code, text, directories) into beautiful Mermaid mind maps.",
        epilog=(
            "Examples:\n"
            "  mindscape src/\n"
            "  mindscape main.py utils.py\n"
            "  cat README.md | mindscape\n"
            "  mindscape app.py --title \"My App Architecture\"\n"
            "  mindscape src/ --output architecture.png\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "paths",
        nargs="*",
        help="Files or directories to analyze",
    )

    parser.add_argument(
        "--title",
        "-t",
        default="Mind Map",
        help="Title for the mind map root node (default: 'Mind Map')",
    )

    parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="Render to PNG via mermaid-cli (requires `mmdc` installed)",
    )

    parser.add_argument(
        "--version",
        "-V",
        action="version",
        version=f"mindscape-cli v{__version__}",
    )

    return parser


def main() -> None:
    """Main entry point for the mindscape CLI."""
    parser = build_parser()
    args = parser.parse_args()

    # Read piped input if available
    piped_text = read_stdin()

    if not args.paths and not piped_text:
        parser.print_help()
        print("\nError: No input provided. Specify files/directories or pipe input.", file=sys.stderr)
        sys.exit(1)

    try:
        mermaid_source = generate_mind_map(
            paths=args.paths,
            title=args.title,
            piped_text=piped_text,
            output_image=args.output,
        )
        print(mermaid_source)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
