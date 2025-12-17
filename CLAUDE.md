# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Manuskript is an open-source writing application for authors, built with Python 3 and PyQt5. It provides outlining, character/plot management, distraction-free writing, and export to various formats via pandoc.

## Development Commands

### Running the Application
```bash
# Run from source
make run
# or directly
bin/manuskript
```

### UI Development
```bash
# Regenerate Python UI files from Qt Designer .ui files
make ui

# This converts all .ui files to _ui.py files using pyuic5
# Pattern: manuskript/ui/foo.ui → manuskript/ui/foo_ui.py
```

### Testing
```bash
# Run all tests with pytest
pytest -vs

# Run specific test file
pytest manuskript/tests/models/test_outlineItem.py -vs

# Run specific test function
pytest manuskript/tests/models/test_outlineItem.py::test_function_name -vs

# Tests require X server on Linux (use xvfb-run in CI)
xvfb-run -s '-screen 0 640x480x24 +extension GLX' pytest -vs
```

### Translation
```bash
# Update translation files from source
make translation

# Compile .ts files to .qm for use in app
make i18n
```

### Building/Packaging
```bash
# Build with PyInstaller (creates dist/ directory)
make pyinstaller

# macOS: Creates .app bundle and .dmg
package/build_osx.sh

# Linux packages
package/create_deb.sh    # Debian/Ubuntu
package/create_rpm.sh    # Fedora/RHEL
```

### Profiling
```bash
make profile      # cProfile output
make lineprof     # Line-by-line profiling
make callgraph    # Generate call graph visualization
```

## Code Architecture

### Application Structure

**Entry Point & Initialization:**
- `bin/manuskript` → `manuskript.main.run()` → `prepare()` then `launch()`
- `prepare()`: Sets up Qt app, logging, translations, theme, creates MainWindow
- `launch()`: Shows window, starts Qt event loop

**Main Window Tabs:**
- TabInfos (0): Project metadata
- TabSummary (1): Multi-level story summaries
- TabPersos (2): Characters
- TabPlots (3): Plot lines
- TabWorld (4): World building
- TabOutline (5): Scene/chapter tree
- TabRedac (6): Text editor
- TabDebug (7): Debug info (hidden)

### Data Model System

All models use **Enum-based column indexing** (`manuskript/enums.py`):
```python
# Example: Outline columns
class Outline(IntEnum):
    title = 0
    POV = 1
    status = 2
    compile = 3
    wordCount = 4
    # ... etc
```

**Model Hierarchy:**
- `abstractModel` (QAbstractItemModel base) → All data models inherit this
- `abstractItem` (tree node base) → Used for hierarchical data
- `outlineItem` (inherits abstractItem + searchableItem) → Chapters/scenes
- Models: `outlineModel`, `characterModel`, `plotModel`, `worldModel`

**Item IDs:**
- Auto-incremented strings: "0", "1", "2", etc.
- Root outline item always has ID "0"
- Models track `nextAvailableID` counter
- Deleted items tracked in `_removedItems` list

**Cross-References:**
Embedded in text using syntax: `{C:5}` (Character 5), `{T:10}` (Text/Outline 10), `{P:3}` (Plot 3), `{W:2}` (World 2)
- Parsed via regex in `manuskript/models/references.py`
- Displayed with syntax highlighting in editors

### Project File Format

**Version 1 (Current)** - Plain text for version control:
```
project.msk/               # Can be folder or ZIP
├── MANUSKRIPT            # Contains "1" (version marker)
├── infos.txt             # Title, author, etc.
├── summary.txt           # 5-level story summary
├── status.txt            # Status labels with colors
├── labels.txt            # Custom labels
├── characters/           # Individual character files
│   └── {ID}-{name}.txt
├── plots/                # Plot files
├── worlds/               # World building items
├── outline/              # Hierarchical folder structure
│   ├── folder.txt        # Folder metadata
│   └── {ID}-{name}.md    # Scene content (Markdown)
├── settings.json         # Project-specific settings
└── revisions.xml         # Revision history
```

**Load/Save:**
- `manuskript/loadSave.py` detects format version
- `manuskript/load_save/version_1.py` handles current format
- `manuskript/load_save/version_0.py` legacy ZIP format (backward compatible)
- Can save as folder or ZIP via `settings.saveToZip` flag

### Settings System

**Three-level configuration:**

1. **QSettings** (OS-specific): Window geometry, app preferences
2. **Project settings** (`settings.json`): Per-project configuration
3. **Module globals** (`manuskript/settings.py`): Runtime state

Access settings directly:
```python
from manuskript import settings
print(settings.spellcheck)
settings.textEditor["font"] = "Courier"
```

Initialize defaults when opening project:
```python
settings.initDefaultValues()  # Load system defaults
settings.applyTooltipStyle()  # Apply custom tooltip colors
```

### UI Code Generation Pattern

Qt Designer workflow:
1. Design UI in Qt Designer → saves `.ui` (XML)
2. Run `make ui` → generates `*_ui.py` with `Ui_ClassName`
3. Wrapper class inherits from both:
```python
class MainWindow(QMainWindow, Ui_MainWindow):
    def __init__(self):
        super().__init__()
        self.setupUi(self)  # Generates UI from auto-generated code
        # Add custom signal connections here
```

**Never edit `*_ui.py` files directly** - they are regenerated by make ui.

### Plugin Architecture

**Exporters** (`manuskript/exporter/`):
- Base class: `basicExporter` or format-specific base
- Registry in `__init__.py` with `getExporterByName()` factory
- Two types:
  - Native: `manuskript/` subdirectory
  - Pandoc-based: `pandoc/` subdirectory (HTML, PDF, plainText, etc.)

**Importers** (`manuskript/importer/`):
- Base class: `abstractImporter` with settings UI framework
- Implement: `startImport(filePath, parentItem, settingsWidget)`
- Returns: `outlineItem` tree to insert into outline
- Supported: Markdown, OPML, Mind Maps, Pandoc formats (HTML, ePub, ODT, DOCX, etc.)

**Adding a new exporter/importer:**
1. Create class inheriting from base
2. Implement required methods
3. Register in `__init__.py`

### Testing Fixtures

Key pytest fixtures (`manuskript/tests/conftest.py`):
- `MW`: Returns MainWindow instance
- `MWNoProject(MW)`: MainWindow with no project loaded
- `MWEmptyProject(MW)`: Creates temp empty project
- `MWSampleProject(MW)`: Loads copy of Acts sample project

Example test:
```python
def test_something(MWEmptyProject):
    mw = MWEmptyProject
    # mw.mdlOutline is the outline model
    # mw.mdlCharacter is the character model
    assert mw.currentProject is not None
```

## Important Patterns

### Model-View Separation
- Models in `manuskript/models/` emit Qt signals
- Views in `manuskript/ui/views/` observe model changes
- Custom delegates for rendering in `manuskript/ui/views/*Delegate.py`

### Markdown-First Text Format
- Outline items stored as `.md` files
- Custom syntax highlighter: `manuskript/ui/highlighters/markdownHighlighter.py`
- Format conversion via pandoc subprocess
- References embedded as `{TYPE:ID}` in markdown

### Revision Tracking
- Stored in `revisions.xml` at project root
- Time-based retention rules in `settings.revisions`
- Smart removal keeps recent edits, gradually thins old ones

### Track Changes System
**Google Docs-style change tracking for collaborative editing**

**Architecture:**
- Character-level change tracking via `QTextDocument.contentsChange` signal
- Data model in `manuskript/models/trackChanges.py` (TrackedChange, TrackedComment, TrackChangesManager)
- Right-side panel UI in `manuskript/ui/views/trackChangesView.py`
- Persistence in `trackchanges.xml` at project root

**Key Components:**
- `TrackChangesManager`: Manages changes per outline item, handles accept/reject, position recalculation
- `TrackedChange`: Stores change type (insertion/deletion), position, content, user, timestamp, status
- `TrackedComment`: Stores comments on text ranges (not yet fully implemented)

**Integration Points:**
- `textEditView.py` (line ~73): Hooks `contentsChange` signal to capture edits
- `outlineItem.py`: Each item has lazy-initialized `trackChangesManager`
- `mainWindow.py` (line ~1646): Registers track changes panel in toolbar
- `version_1.py`: Save/load functions for `trackchanges.xml`

**Settings:**
- `trackChangesEnabled`: Toggle tracking on/off
- `trackChangesShowInline`: Show markup vs clean view (not yet implemented)
- `trackChangesUsername`: Override system username (optional)

**Current Status:**
- ✅ Core tracking (insertions/deletions)
- ✅ Accept/reject individual changes
- ✅ Save/load persistence
- ✅ Real-time panel updates
- ⚠️ Inline visual highlighting (code exists but not integrated)
- ⚠️ Comments functionality (UI exists, logic not implemented)
- ⚠️ Change merging (needs optimization for rapid typing)

**Known Issues:**
- Change merging creates one change per character (should group rapid edits)
- Position recalculation may have edge cases with multiple changes
- Inline highlighter (`trackChangesHighlighter.py`) not yet integrated into MDEditView

**Testing Notes:**
See `TRACK_CHANGES_STATUS.md` for detailed testing checklist and known issues

### Translation System
- Qt's `QTranslator` with `.ts` → `.qm` compilation
- 78+ language directories in `i18n/`
- Update sources: `make translation` (uses pylupdate5)
- Compile: `make i18n` (uses lrelease)
- Load logic in `manuskript/main.py` with fallback chain

## Version Management

Version defined in `manuskript/version.py`:
```python
__version__ = "0.17.0-{hash}-{hash}"
```

Build scripts update this with git commit hash via `util/hashed_version.py` before packaging.

## Common Issues

**Spellcheck not working:**
- Requires pyenchant and system dictionaries
- Check `settings.spellcheck` and `settings.dict`

**UI not updating after code changes:**
- Run `make ui` to regenerate UI files from .ui sources

**Import/Export crashes:**
- Verify pandoc is installed and in PATH
- Check `--debug` output for detailed error logs

**Qt version compatibility:**
- Developed with PyQt5 5.15.x
- Some Qt 5.11/5.12 versions have known issues (see CHANGELOG)

## File Encoding

All text files use **UTF-8 encoding**. When reading/writing files:
```python
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()
```

## Debugging

Enable debug mode:
```bash
bin/manuskript --debug
```

Launch with IPython console (if installed):
```python
# In main.py, set:
IPYTHON = True
```

Access from console:
```python
from manuskript.functions import mainWindow
mw = mainWindow()
# Inspect state, models, etc.
```
