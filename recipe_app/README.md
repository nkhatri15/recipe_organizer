# Simple Recipe Organizer

Local desktop application for managing personal recipes by category.

## Getting Started

```bash
cd recipe_app
python main.py
```

The first run creates `recipes.db` with a few sample recipes and ensures an `images/` folder exists for your photos.

## Features
- View recipes by category (Breakfast, Lunch, Snacks, Dinner)
- Add, edit, and delete recipes
- Store ingredients and instructions as multi-line text
- Optionally attach an image path for each recipe

## Requirements
- Python 3.8+
- Tkinter (bundled with most Python distributions)
- SQLite (bundled with Python via `sqlite3`)

## Notes
- Supported image formats depend on Tkinter; PNG and GIF work out of the box. JPEG support may require additional libraries on some systems.
- Images are referenced by file path and are not copied by default.

