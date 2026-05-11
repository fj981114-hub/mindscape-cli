# mindscape-cli

**Turn any input into beautiful Mermaid mind maps.**

`mindscape` analyzes code files, text, and directories to produce structured
[Mermaid](https://mermaid.js.org/) mind map diagrams. Pipe in anything —
source code, documentation, a directory tree — and get back a visual map of
its structure.

## Installation

```bash
# Install from source (dev mode)
cd clis/mindscape-cli
pip install -e .

# Or install directly
pip install .
```

Optional: to render mind maps as PNG images, install mermaid-cli:

```bash
npm install -g @mermaid-js/mermaid-cli
```

## Usage

### Analyze a file

```bash
mindscape app.py
```

Output:

```mermaid
mindmap
  root((Mind Map))
    [Imports]
      [os]
      [sys]
      [json]
    [Classes]
      (ConfigParser)
        [load()]
        [validate()]
      (APIClient)
        [get()]
        [post()]
    [Functions]
      (main())
      (setup_logging())
```

### Analyze a directory

```bash
mindscape src/
```

### Pipe input

```bash
cat README.md | mindscape --title "Project README"
```

### Multiple inputs

```bash
mindscape main.py utils.py config.py --title "My App"
```

### Render to PNG (requires mermaid-cli)

```bash
mindscape src/ --output architecture.png
```

## How It Works

1. **Python code** — parsed with `ast` to extract classes, methods, functions, and imports
2. **JavaScript/TypeScript** — regex-based extraction of classes, functions, imports, exports
3. **Plain text** — frequency analysis for keywords, topic phrases, and section headings
4. **Directories** — recursive tree walk for structure

All inputs are merged into a single Mermaid mind map graph.

## Output Format

The tool outputs standard [Mermaid mind map](https://mermaid.js.org/syntax/mindmap.html) syntax,
compatible with any Mermaid renderer (GitHub Markdown, mermaid.live, mermaid-cli, etc.).

## Example Screenshots

```

┌─────────────────────────────────────────────────┐
│                 Mind Map                         │
│          ┌─────────────────┐                     │
│          │   Imports        │                     │
│          │  ┌─ os          │                     │
│          │  ├─ sys         │                     │
│          │  └─ json        │                     │
│          ├─────────────────┤                     │
│          │   Classes       │                     │
│          │  ┌─ ConfigParser│                     │
│          │  │  ├─ load()   │                     │
│          │  │  └─ validate()│                    │
│          │  └─ APIClient   │                     │
│          │     ├─ get()    │                     │
│          │     └─ post()   │                     │
│          ├─────────────────┤                     │
│          │   Functions     │                     │
│          │  ├─ main()     │                     │
│          │  └─ setup_logging()                  │
│          └─────────────────┘                     │
└─────────────────────────────────────────────────┘

```

## API

```python
from mindscape_cli.core import generate_mind_map

# Generate a mind map
mm = generate_mind_map(paths=["src/"], title="My Project")
print(mm)

# Render to PNG
mm = generate_mind_map(
    paths=["app.py"],
    output_image="diagram.png"
)
```

## License

MIT
