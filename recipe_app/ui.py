"""
Tkinter UI for the Simple Recipe Organizer application.
"""

from __future__ import annotations

import shutil
import tkinter as tk
import uuid
import random
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional, List, Dict, Any
import re

from db import RecipeDB
from importer import RecipeImportError, fetch_recipe_from_url
from ocr_importer import OCRImportError, extract_recipe_from_image

# Try to import PIL for JPEG support
try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


CATEGORIES = ("Breakfast", "Lunch", "Snacks", "Dinner", "Dips and Smoothies")


@dataclass
class RecipeFormData:
    title: str = ""
    category: str = CATEGORIES[0]
    ingredients: str = ""
    instructions: str = ""
    image_path: str = ""
    tags: str = ""


class RecipeApp:
    """Main Tkinter application controller."""

    def __init__(self, root: tk.Tk, database: RecipeDB) -> None:
        self.root = root
        self.db = database
        self.current_category: Optional[str] = None
        self.loaded_image: Optional[tk.PhotoImage] = None
        self.images_dir = Path(__file__).resolve().parent / "images"
        self.images_dir.mkdir(exist_ok=True)
        self.assistant = None  # Will be initialized when needed
        self.current_meal_plan = None  # Store the current meal plan data
        self.current_meal_plan_days = 7  # Store number of days

        self.root.title("Simple Recipe Organizer")
        self.root.geometry("960x640")
        self.root.minsize(800, 500)

        self._build_layout()
        self.show_category(None)

    def _build_layout(self) -> None:
        self.header_frame = ttk.Frame(self.root, padding=(10, 10))
        self.header_frame.pack(fill=tk.X)

        ttk.Label(
            self.header_frame,
            text="Simple Recipe Organizer",
            style="Header.TLabel",
            font=("Segoe UI", 18, "bold"),
        ).pack(side=tk.LEFT)

        # Category buttons
        self.nav_frame = ttk.Frame(self.root, padding=(10, 0))
        self.nav_frame.pack(fill=tk.X)

        for category in CATEGORIES:
            ttk.Button(
                self.nav_frame,
                text=category,
                command=lambda c=category: self.show_category(c),
                width=15,
            ).pack(side=tk.LEFT, padx=2, pady=5)

        ttk.Button(
            self.nav_frame,
            text="Gallery",
            command=self.show_gallery,
            width=15,
        ).pack(side=tk.RIGHT, padx=2)
        ttk.Button(
            self.nav_frame,
            text="Calendar View",
            command=self.show_calendar_view,
            width=18,
        ).pack(side=tk.RIGHT, padx=2)

        ttk.Button(
            self.nav_frame,
            text="Import from Image",
            command=self.show_import_image_form,
            width=18,
        ).pack(side=tk.RIGHT, padx=2)

        ttk.Button(
            self.nav_frame,
            text="Import from URL",
            command=self.show_import_form,
            width=18,
        ).pack(side=tk.RIGHT, padx=2)
        
        ttk.Button(
            self.nav_frame,
            text="Add New Recipe",
            command=self.show_add_form,
            width=18,
        ).pack(side=tk.RIGHT, padx=2)
        
        ttk.Button(
            self.nav_frame,
            text="🤖 AI Assistant",
            command=self.show_chat,
            width=18,
        ).pack(side=tk.RIGHT, padx=2)

        ttk.Separator(self.root).pack(fill=tk.X, padx=10, pady=5)

        self.content_frame = ttk.Frame(self.root, padding=10)
        self.content_frame.pack(fill=tk.BOTH, expand=True)

    def _clear_content(self) -> None:
        for child in self.content_frame.winfo_children():
            child.destroy()
        self.loaded_image = None
        self.calendar_images = []

    # Views -----------------------------------------------------------------

    def show_category(self, category: Optional[str]) -> None:
        """Render the list of recipes for the given category."""
        self.current_category = category
        self._clear_content()

        title = f"{category} Recipes" if category else "All Recipes"
        ttk.Label(self.content_frame, text=title, font=("Segoe UI", 14, "bold")).pack(
            anchor=tk.W
        )

        recipes = self.db.list_recipes(category)
        if not recipes:
            ttk.Label(
                self.content_frame,
                text="No recipes yet. Add your first recipe!",
            ).pack(pady=20)
            return

        columns = ("title", "category")
        tree = ttk.Treeview(
            self.content_frame,
            columns=columns,
            show="headings",
            height=15,
        )
        tree.heading("title", text="Title")
        tree.heading("category", text="Category")
        tree.column("title", width=260)
        tree.column("category", width=120)
        tree.pack(fill=tk.BOTH, expand=True, pady=10)

        for recipe in recipes:
            tree.insert("", tk.END, iid=str(recipe["id"]), values=(recipe["title"], recipe["category"]))

        tree.bind("<Double-1>", lambda event: self._open_selected_recipe(tree))

        btn_container = ttk.Frame(self.content_frame)
        btn_container.pack(anchor=tk.E, pady=5)
        
        ttk.Button(
            btn_container,
            text="View Selected",
            command=lambda: self._open_selected_recipe(tree),
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            btn_container,
            text="Delete Selected",
            command=lambda: self._delete_selected_recipe(tree),
        ).pack(side=tk.LEFT, padx=5)

    def _open_selected_recipe(self, tree: ttk.Treeview) -> None:
        selection = tree.selection()
        if not selection:
            messagebox.showinfo("Select Recipe", "Please choose a recipe to view.")
            return
        recipe_id = int(selection[0])
        self.show_recipe_detail(recipe_id)

    def _delete_selected_recipe(self, tree: ttk.Treeview) -> None:
        selection = tree.selection()
        if not selection:
            messagebox.showinfo("Select Recipe", "Please choose a recipe to delete.")
            return
        recipe_id = int(selection[0])
        recipe = self.db.get_recipe(recipe_id)
        if not recipe:
            messagebox.showerror("Not Found", "Recipe could not be found.")
            return
        
        confirm = messagebox.askyesno(
            "Delete Recipe",
            f"Are you sure you want to delete '{recipe['title']}'?\n\nThis action cannot be undone."
        )
        if not confirm:
            return
        
        self.db.delete_recipe(recipe_id)
        messagebox.showinfo("Recipe Deleted", f"'{recipe['title']}' has been removed successfully.")
        self.show_category(self.current_category)

    def show_gallery(self) -> None:
        """Display all recipes with images in a gallery grid layout."""
        self.current_category = None
        self._clear_content()
        
        ttk.Label(
            self.content_frame,
            text="Recipe Gallery",
            font=("Segoe UI", 14, "bold")
        ).pack(anchor=tk.W, pady=(0, 10))
        
        recipes = self.db.list_recipes()
        recipes_with_images = [r for r in recipes if r.get("image_path")]
        
        if not recipes_with_images:
            ttk.Label(
                self.content_frame,
                text="No recipes with images yet. Add images to your recipes to see them here!",
                font=("Segoe UI", 10)
            ).pack(pady=40)
            return
        
        # Create scrollable frame for gallery
        canvas_frame = ttk.Frame(self.content_frame)
        canvas_frame.pack(fill=tk.BOTH, expand=True)
        
        canvas = tk.Canvas(canvas_frame, bg="white")
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # Grid layout for images (3 columns)
        COLUMNS = 3
        THUMBNAIL_SIZE = 200
        
        for idx, recipe in enumerate(recipes_with_images):
            row = idx // COLUMNS
            col = idx % COLUMNS
            
            # Create frame for each recipe card
            card_frame = ttk.Frame(scrollable_frame, relief=tk.RAISED, borderwidth=1)
            card_frame.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
            
            # Load and display image thumbnail
            image_path = Path(recipe["image_path"])
            if image_path.exists():
                try:
                    if HAS_PIL:
                        pil_image = Image.open(image_path)
                        # Create thumbnail
                        pil_image.thumbnail((THUMBNAIL_SIZE, THUMBNAIL_SIZE), Image.Resampling.LANCZOS)
                        thumb_image = ImageTk.PhotoImage(pil_image)
                    else:
                        if image_path.suffix.lower() in ('.jpg', '.jpeg'):
                            ttk.Label(
                                card_frame,
                                text="JPEG\n(Install Pillow)",
                                width=20,
                                justify=tk.CENTER
                            ).pack(pady=5)
                            thumb_image = None
                        else:
                            # Try to load with Tkinter
                            thumb_image = tk.PhotoImage(file=str(image_path))
                            # Resize if needed
                            if thumb_image.width() > THUMBNAIL_SIZE or thumb_image.height() > THUMBNAIL_SIZE:
                                # Tkinter doesn't have easy resize, so we'll just use it as is
                                pass
                    
                    if thumb_image:
                        img_label = ttk.Label(card_frame, image=thumb_image, cursor="hand2")
                        img_label.image = thumb_image  # Keep a reference
                        img_label.pack(pady=5)
                        img_label.bind(
                            "<Button-1>",
                            lambda e, rid=recipe["id"]: self.show_recipe_detail(rid)
                        )
                except Exception as e:
                    ttk.Label(
                        card_frame,
                        text=f"Image Error\n{image_path.name}",
                        width=20,
                        justify=tk.CENTER,
                        foreground="red"
                    ).pack(pady=5)
            else:
                ttk.Label(
                    card_frame,
                    text="Image\nNot Found",
                    width=20,
                    justify=tk.CENTER,
                    foreground="gray"
                ).pack(pady=5)
            
            # Recipe title
            title_label = ttk.Label(
                card_frame,
                text=recipe["title"],
                font=("Segoe UI", 10, "bold"),
                cursor="hand2",
                wraplength=THUMBNAIL_SIZE
            )
            title_label.pack(pady=5)
            title_label.bind(
                "<Button-1>",
                lambda e, rid=recipe["id"]: self.show_recipe_detail(rid)
            )
            
            # Category badge
            ttk.Label(
                card_frame,
                text=recipe["category"],
                font=("Segoe UI", 8),
                foreground="gray"
            ).pack(pady=2)
        
        # Configure grid weights
        for i in range(COLUMNS):
            scrollable_frame.columnconfigure(i, weight=1)
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Bind mousewheel scrolling (works on Windows and Linux)
        def _on_mousewheel(event):
            if event.delta:
                # Windows
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            else:
                # Linux
                if event.num == 4:
                    canvas.yview_scroll(-1, "units")
                elif event.num == 5:
                    canvas.yview_scroll(1, "units")
        
        # Bind to canvas and scrollable frame
        def bind_mousewheel(widget):
            widget.bind("<MouseWheel>", _on_mousewheel)
            widget.bind("<Button-4>", _on_mousewheel)
            widget.bind("<Button-5>", _on_mousewheel)
        
        bind_mousewheel(canvas)
        bind_mousewheel(scrollable_frame)

    def show_calendar_view(self, meal_plan_data: Optional[List[Dict]] = None, days: int = 7) -> None:
        """Display a calendar-style weekly view with recipe suggestions.
        
        Args:
            meal_plan_data: Optional meal plan data from assistant (list of day plans)
            days: Number of days to display (default: 7)
        """
        self.current_category = None
        self._clear_content()

        ttk.Label(
            self.content_frame,
            text="Weekly Calendar (Breakfast / Lunch / Dinner)",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor=tk.W, pady=(0, 10))

        # Controls
        controls = ttk.Frame(self.content_frame)
        controls.pack(fill=tk.X, pady=(0, 8))
        
        if meal_plan_data:
            ttk.Label(
                controls,
                text="📅 Meal Plan from Assistant",
                font=("Segoe UI", 10, "bold"),
                foreground="#0066cc",
            ).pack(side=tk.LEFT, padx=(0, 10))
        
        ttk.Button(
            controls,
            text="Shuffle (Random)",
            command=lambda: self.show_calendar_view(None, days),
            width=15,
        ).pack(side=tk.LEFT)

        # Scrollable area
        canvas_frame = ttk.Frame(self.content_frame)
        canvas_frame.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(canvas_frame, bg="white")
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)

        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.calendar_images = []

        DAYS = days
        MEALS = ["Breakfast", "Lunch", "Dinner"]

        # Header row
        header_frame = ttk.Frame(scrollable_frame, padding=(5, 5))
        header_frame.grid(row=0, column=0, sticky="nsew")
        ttk.Label(header_frame, text="", width=18).grid(row=0, column=0, padx=4, pady=4)
        for d in range(1, DAYS + 1):
            ttk.Label(
                header_frame,
                text=f"Day {d}",
                font=("Segoe UI", 10, "bold"),
                padding=(4, 4),
            ).grid(row=0, column=d, padx=4, pady=4)

        # Prepare recipe data
        if meal_plan_data:
            # Use meal plan data from assistant
            by_cat = {}
            for day_plan in meal_plan_data:
                day_num = day_plan.get("day", 1)
                meals = day_plan.get("meals", {})
                for meal_type, meal_data in meals.items():
                    if meal_type not in MEALS:
                        continue
                    if meal_type not in by_cat:
                        by_cat[meal_type] = []
                    
                    # meal_data can be a dict with id/title or just a string
                    if isinstance(meal_data, dict):
                        recipe_id = meal_data.get("id")
                        if recipe_id:
                            recipe = self.db.get_recipe(recipe_id)
                            if recipe:
                                by_cat[meal_type].append((day_num - 1, recipe))
                    elif isinstance(meal_data, str) and meal_data != "No recipe available":
                        # Try to find recipe by title
                        all_recipes = self.db.list_recipes()
                        recipe = next((r for r in all_recipes if r["title"] == meal_data), None)
                        if recipe:
                            by_cat[meal_type].append((day_num - 1, recipe))
            
            # Create a mapping: day_index -> recipe for each meal type
            meal_plan_map = {}
            for meal_type in MEALS:
                meal_plan_map[meal_type] = {}
                for day_idx, recipe in by_cat.get(meal_type, []):
                    meal_plan_map[meal_type][day_idx] = recipe
        else:
            # Random recipes (original behavior)
            recipes = self.db.list_recipes()
            by_cat = {"Breakfast": [], "Lunch": [], "Dinner": []}
            for r in recipes:
                cat = r.get("category")
                if cat in by_cat:
                    by_cat[cat].append(r)

            if not recipes:
                ttk.Label(self.content_frame, text="No recipes found. Add some to see them here.").pack(
                    anchor=tk.W, pady=10
                )
                return

            # Shuffle per category
            import random
            for cat in by_cat:
                random.shuffle(by_cat[cat])

            def take(cat: str) -> Optional[Dict[str, Any]]:
                items = by_cat.get(cat, [])
                if not items:
                    return None
                return items.pop(0)
            
            meal_plan_map = None

        # Grid rows: meals; columns: days
        for r_idx, meal_type in enumerate(MEALS, start=1):
            ttk.Label(
                header_frame,
                text=meal_type,
                font=("Segoe UI", 10, "bold"),
                padding=(4, 4),
            ).grid(row=r_idx, column=0, padx=4, pady=6, sticky="w")

            for d in range(1, DAYS + 1):
                cell = ttk.Frame(header_frame, relief=tk.RIDGE, padding=6)
                cell.grid(row=r_idx, column=d, padx=4, pady=4, sticky="nsew")

                if meal_plan_map:
                    # Use meal plan data
                    recipe = meal_plan_map.get(meal_type, {}).get(d - 1)
                else:
                    # Use random recipe
                    recipe = take(meal_type)
                
                title = recipe["title"] if recipe else "No recipe available"
                ttk.Label(
                    cell,
                    text=title,
                    font=("Segoe UI", 9, "bold" if recipe else "normal"),
                    wraplength=140,
                    justify=tk.LEFT,
                ).pack(anchor=tk.W)

                if recipe and recipe.get("image_path"):
                    thumb = self._load_thumbnail(Path(recipe["image_path"]), 110)
                    if thumb:
                        img_label = ttk.Label(cell, image=thumb, cursor="hand2")
                        img_label.image = thumb
                        self.calendar_images.append(thumb)
                        img_label.pack(anchor=tk.W, pady=4)
                        img_label.bind("<Button-1>", lambda e, rid=recipe["id"]: self.show_recipe_detail(rid))

                if recipe:
                    ttk.Button(
                        cell,
                        text="View",
                        command=lambda rid=recipe["id"]: self.show_recipe_detail(rid),
                    ).pack(anchor=tk.W, pady=(2, 0))

        # Make columns stretch
        for d in range(DAYS + 1):
            header_frame.columnconfigure(d, weight=1)
        for r in range(len(MEALS) + 1):
            header_frame.rowconfigure(r, weight=1)

    def _load_thumbnail(self, image_path: Path, size: int = 120) -> Optional[tk.PhotoImage]:
        """Load a small thumbnail image; returns PhotoImage or None."""
        if not image_path.exists():
            return None
        try:
            if HAS_PIL:
                pil_image = Image.open(image_path)
                pil_image.thumbnail((size, size), Image.Resampling.LANCZOS)
                thumb = ImageTk.PhotoImage(pil_image)
            else:
                thumb = tk.PhotoImage(file=str(image_path))
                if thumb.width() > size or thumb.height() > size:
                    # No easy resize without PIL; still return
                    pass
            return thumb
        except Exception:
            return None
    def show_import_form(self) -> None:
        """Render the URL import form for fetching recipes from the web."""
        self.current_category = None
        self._clear_content()

        ttk.Label(
            self.content_frame,
            text="Import Recipe from URL",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(
            self.content_frame,
            text="Paste a recipe link (supports pages that expose schema.org Recipe metadata).",
            wraplength=600,
        ).pack(anchor=tk.W, pady=(0, 10))

        form_frame = ttk.Frame(self.content_frame)
        form_frame.pack(fill=tk.X, pady=10)

        url_var = tk.StringVar()
        url_entry = ttk.Entry(form_frame, textvariable=url_var, width=70)
        url_entry.grid(
            row=0, column=0, sticky=tk.EW, padx=(0, 8)
        )
        ttk.Button(
            form_frame,
            text="Fetch Recipe",
            command=lambda: self._import_from_url(url_var.get().strip()),
            width=18,
        ).grid(row=0, column=1, sticky=tk.W)

        form_frame.columnconfigure(0, weight=1)
        url_entry.focus_set()

        ttk.Label(
            self.content_frame,
            text="After fetching, review the details and click Save to add the recipe.",
            foreground="gray",
            wraplength=600,
        ).pack(anchor=tk.W, pady=(10, 0))

    def show_import_image_form(self) -> None:
        """Render the image import form for OCR-based recipe creation."""
        self.current_category = None
        self._clear_content()

        ttk.Label(
            self.content_frame,
            text="Import Recipe from Image",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(
            self.content_frame,
            text=(
                "Select an image that contains recipe text (e.g., a page from a cookbook). "
                "The app will run OCR to extract the title, ingredients, and instructions."
            ),
            wraplength=600,
        ).pack(anchor=tk.W, pady=(0, 10))

        form_frame = ttk.Frame(self.content_frame)
        form_frame.pack(fill=tk.X, pady=10)

        image_var = tk.StringVar()
        image_entry = ttk.Entry(form_frame, textvariable=image_var, width=60)
        image_entry.grid(row=0, column=0, sticky=tk.EW, padx=(0, 8))
        ttk.Button(
            form_frame,
            text="Browse...",
            command=lambda: self._browse_image(image_var),
        ).grid(row=0, column=1, sticky=tk.W)

        ttk.Button(
            form_frame,
            text="Process Image",
            command=lambda: self._import_from_image(image_var.get().strip()),
            width=18,
        ).grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(10, 0))

        form_frame.columnconfigure(0, weight=1)
        image_entry.focus_set()

        ttk.Label(
            self.content_frame,
            text=(
                "Tip: Ensure the text is clear and well lit for best OCR results. "
                "You can edit any extracted fields before saving."
            ),
            foreground="gray",
            wraplength=600,
        ).pack(anchor=tk.W, pady=(10, 0))

    def _import_from_url(self, url: str) -> None:
        """Fetch a recipe from the supplied URL and open it in the form for review."""
        if not url:
            messagebox.showerror("Import Recipe", "Please enter a recipe URL to import.")
            return

        self.root.config(cursor="wait")
        self.root.update_idletasks()
        try:
            imported = fetch_recipe_from_url(url)
        except RecipeImportError as exc:
            messagebox.showerror("Import Failed", str(exc))
            return
        except Exception as exc:  # pragma: no cover - defensive guard
            messagebox.showerror("Import Failed", f"Unexpected error: {exc}")
            return
        finally:
            self.root.config(cursor="")

        notes: list[str] = []

        original_category = imported.category.strip() if imported.category else ""
        category = original_category if original_category in CATEGORIES else CATEGORIES[0]
        if original_category and original_category not in CATEGORIES:
            notes.append(f"Original Category: {original_category}")

        instructions = imported.instructions.strip()
        if imported.nutrition:
            notes.append("Nutrition Information:\n" + imported.nutrition.strip())
        if imported.image_url:
            notes.append(f"Image URL: {imported.image_url.strip()}")
        notes.append(f"Source: {url}")

        if notes:
            notes_block = "\n\n".join(notes)
            instructions = (
                f"{instructions}\n\n{notes_block}".strip() if instructions else notes_block
            )

        form_data = RecipeFormData(
            title=imported.title.strip() if imported.title else "",
            category=category,
            ingredients=imported.ingredients.strip() if imported.ingredients else "",
            instructions=instructions,
            image_path="",
        )

        self._show_form(
            "Import Recipe",
            form_data,
            on_submit=self._handle_add,
            on_cancel=self.show_import_form,
        )

        messagebox.showinfo(
            "Recipe Imported",
            "Review the imported recipe information. Update any fields as needed and click Save to add it.",
        )

    def _import_from_image(self, image_path: str) -> None:
        """Run OCR on the selected image and open the form for review."""
        if not image_path:
            messagebox.showerror("Import Recipe", "Please select an image to process.")
            return

        path = Path(image_path)
        if not path.exists():
            messagebox.showerror(
                "Import Recipe", f"The image file was not found:\n{image_path}"
            )
            return

        self.root.config(cursor="wait")
        self.root.update_idletasks()
        try:
            imported = extract_recipe_from_image(path)
        except OCRImportError as exc:
            messagebox.showerror("Import Failed", str(exc))
            return
        except Exception as exc:  # pragma: no cover - defensive guard
            messagebox.showerror("Import Failed", f"Unexpected error: {exc}")
            return
        finally:
            self.root.config(cursor="")

        form_data = RecipeFormData(
            title=imported.title.strip() if imported.title else "",
            category=CATEGORIES[0],
            ingredients=imported.ingredients.strip() if imported.ingredients else "",
            instructions=imported.instructions.strip() if imported.instructions else "",
            image_path=str(path),
        )

        self._show_form(
            "Import Recipe from Image",
            form_data,
            on_submit=self._handle_add,
            on_cancel=self.show_import_image_form,
        )

        messagebox.showinfo(
            "Recipe Imported",
            "Review the extracted recipe information. Update any fields as needed and click Save to add it.",
        )

    def show_recipe_detail(self, recipe_id: int) -> None:
        recipe = self.db.get_recipe(recipe_id)
        if not recipe:
            messagebox.showerror("Not Found", "Recipe could not be found.")
            self.show_category(self.current_category)
            return

        self._clear_content()

        ttk.Label(
            self.content_frame,
            text=recipe["title"],
            font=("Segoe UI", 16, "bold"),
        ).pack(anchor=tk.W, pady=(0, 10))

        meta_frame = ttk.Frame(self.content_frame)
        meta_frame.pack(fill=tk.X, pady=5)
        ttk.Label(meta_frame, text=f"Category: {recipe['category']}").pack(
            anchor=tk.W
        )
        if recipe.get("tags"):
            tags_text = recipe["tags"]
            ttk.Label(meta_frame, text=f"Tags: {tags_text}").pack(
                anchor=tk.W
            )

        if recipe.get("image_path"):
            image_frame = ttk.Frame(self.content_frame)
            image_frame.pack(anchor=tk.W, pady=5)
            self._display_image(Path(recipe["image_path"]), image_frame)

        ttk.Label(
            self.content_frame, text="Ingredients", font=("Segoe UI", 12, "bold")
        ).pack(anchor=tk.W, pady=(10, 2))
        ingredients_box = tk.Text(
            self.content_frame, height=8, wrap=tk.WORD, state=tk.NORMAL
        )
        ingredients_box.insert(tk.END, recipe["ingredients"])
        ingredients_box.config(state=tk.DISABLED)
        ingredients_box.pack(fill=tk.BOTH, expand=False)

        ttk.Label(
            self.content_frame, text="Instructions", font=("Segoe UI", 12, "bold")
        ).pack(anchor=tk.W, pady=(10, 2))
        instructions_box = tk.Text(
            self.content_frame, height=12, wrap=tk.WORD, state=tk.NORMAL
        )
        instructions_box.insert(tk.END, recipe["instructions"])
        instructions_box.config(state=tk.DISABLED)
        instructions_box.pack(fill=tk.BOTH, expand=True)

        btn_frame = ttk.Frame(self.content_frame)
        btn_frame.pack(fill=tk.X, pady=10)

        ttk.Button(
            btn_frame,
            text="Back",
            command=lambda: self.show_category(self.current_category),
        ).pack(side=tk.LEFT)

        ttk.Button(
            btn_frame,
            text="Edit",
            command=lambda: self.show_edit_form(recipe_id),
        ).pack(side=tk.LEFT, padx=5)

        ttk.Button(
            btn_frame,
            text="Delete",
            command=lambda: self._delete_recipe(recipe_id),
        ).pack(side=tk.RIGHT)

    def _display_image(self, image_path: Path, parent: ttk.Frame) -> None:
        """Display an image, supporting PNG, GIF, and JPEG (with PIL)."""
        if not image_path.exists():
            ttk.Label(parent, text=f"Image not found: {image_path}").pack(anchor=tk.W)
            return
        
        try:
            if HAS_PIL:
                # Use PIL for JPEG and other formats
                pil_image = Image.open(image_path)
                # Resize if too large (max 400px width)
                if pil_image.width > 400:
                    ratio = 400 / pil_image.width
                    new_height = int(pil_image.height * ratio)
                    pil_image = pil_image.resize((400, new_height), Image.Resampling.LANCZOS)
                self.loaded_image = ImageTk.PhotoImage(pil_image)
            else:
                # Fallback to Tkinter's PhotoImage (PNG, GIF only)
                if image_path.suffix.lower() in ('.jpg', '.jpeg'):
                    ttk.Label(
                        parent,
                        text=f"JPEG support requires Pillow library.\nInstall with: pip install Pillow"
                    ).pack(anchor=tk.W)
                    return
                self.loaded_image = tk.PhotoImage(file=str(image_path))
        except Exception as e:
            ttk.Label(
                parent,
                text=f"Unable to load image: {image_path.name}\nError: {str(e)}"
            ).pack(anchor=tk.W)
            return
        
        ttk.Label(parent, image=self.loaded_image).pack(anchor=tk.W)
        ttk.Label(parent, text=str(image_path)).pack(anchor=tk.W)

    # Forms -----------------------------------------------------------------

    def show_add_form(self) -> None:
        self._show_form("Add Recipe", RecipeFormData(), on_submit=self._handle_add)

    def show_edit_form(self, recipe_id: int) -> None:
        recipe = self.db.get_recipe(recipe_id)
        if not recipe:
            messagebox.showerror("Not Found", "Recipe could not be found.")
            return
        form_data = RecipeFormData(
            title=recipe["title"],
            category=recipe["category"],
            ingredients=recipe["ingredients"],
            instructions=recipe["instructions"],
            image_path=recipe.get("image_path") or "",
            tags=recipe.get("tags") or "",
        )
        self._show_form(
            "Edit Recipe",
            form_data,
            on_submit=lambda data: self._handle_edit(recipe_id, data),
        )

    def _show_form(
        self,
        title: str,
        form_data: RecipeFormData,
        on_submit,
        on_cancel=None,
    ) -> None:
        self._clear_content()
        ttk.Label(self.content_frame, text=title, font=("Segoe UI", 16, "bold")).pack(
            anchor=tk.W, pady=(0, 10)
        )

        form_frame = ttk.Frame(self.content_frame)
        form_frame.pack(fill=tk.BOTH, expand=True)

        # Title
        ttk.Label(form_frame, text="Title").grid(row=0, column=0, sticky=tk.W, pady=5)
        title_var = tk.StringVar(value=form_data.title)
        ttk.Entry(form_frame, textvariable=title_var, width=60).grid(
            row=0, column=1, sticky=tk.W, pady=5
        )

        # Category
        ttk.Label(form_frame, text="Category").grid(
            row=1, column=0, sticky=tk.W, pady=5
        )
        category_var = tk.StringVar(
            value=form_data.category if form_data.category in CATEGORIES else CATEGORIES[0]
        )
        category_menu = ttk.Combobox(
            form_frame, textvariable=category_var, values=CATEGORIES, state="readonly"
        )
        category_menu.grid(row=1, column=1, sticky=tk.W, pady=5)

        # Ingredients
        ttk.Label(form_frame, text="Ingredients").grid(
            row=2, column=0, sticky=tk.NW, pady=5
        )
        ingredients_text = tk.Text(form_frame, width=60, height=8, wrap=tk.WORD)
        ingredients_text.insert(tk.END, form_data.ingredients)
        ingredients_text.grid(row=2, column=1, sticky=tk.W, pady=5)

        # Instructions
        ttk.Label(form_frame, text="Instructions").grid(
            row=3, column=0, sticky=tk.NW, pady=5
        )
        instructions_text = tk.Text(form_frame, width=60, height=10, wrap=tk.WORD)
        instructions_text.insert(tk.END, form_data.instructions)
        instructions_text.grid(row=3, column=1, sticky=tk.W, pady=5)

        # Image path
        ttk.Label(form_frame, text="Image Path (optional)").grid(
            row=4, column=0, sticky=tk.W, pady=5
        )
        image_var = tk.StringVar(value=form_data.image_path)
        image_entry = ttk.Entry(form_frame, textvariable=image_var, width=60)
        image_entry.grid(row=4, column=1, sticky=tk.W, pady=5)
        ttk.Button(
            form_frame,
            text="Browse...",
            command=lambda: self._browse_image(image_var),
        ).grid(row=4, column=2, padx=5)

        # Tags
        ttk.Label(form_frame, text="Tags (optional)").grid(
            row=5, column=0, sticky=tk.W, pady=5
        )
        tags_var = tk.StringVar(value=form_data.tags)
        tags_entry = ttk.Entry(form_frame, textvariable=tags_var, width=60)
        tags_entry.grid(row=5, column=1, sticky=tk.W, pady=5)
        ttk.Label(
            form_frame,
            text="Comma-separated (e.g., 'for evan only, for friends')",
            font=("Segoe UI", 8),
            foreground="gray"
        ).grid(row=6, column=1, sticky=tk.W)

        # Buttons
        btn_frame = ttk.Frame(self.content_frame)
        btn_frame.pack(fill=tk.X, pady=10)
        if on_cancel is None:
            on_cancel = lambda: self.show_category(self.current_category)
        ttk.Button(
            btn_frame,
            text="Cancel",
            command=on_cancel,
        ).pack(side=tk.LEFT)
        ttk.Button(
            btn_frame,
            text="Save",
            command=lambda: self._submit_form(
                on_submit,
                RecipeFormData(
                    title=title_var.get().strip(),
                    category=category_var.get(),
                    ingredients=ingredients_text.get("1.0", tk.END).strip(),
                    instructions=instructions_text.get("1.0", tk.END).strip(),
                    image_path=image_var.get().strip(),
                    tags=tags_var.get().strip(),
                ),
            ),
        ).pack(side=tk.RIGHT)

        form_frame.columnconfigure(1, weight=1)

    def _submit_form(self, on_submit, data: RecipeFormData) -> None:
        if not data.title:
            messagebox.showerror("Validation Error", "Title is required.")
            return
        if not data.ingredients:
            messagebox.showerror("Validation Error", "Ingredients are required.")
            return
        if not data.instructions:
            messagebox.showerror("Validation Error", "Instructions are required.")
            return
        on_submit(data)

    def _copy_image_to_folder(self, image_path: str) -> Optional[str]:
        """Copy image to images folder and return the new path."""
        if not image_path or not image_path.strip():
            return None
        
        source = Path(image_path)
        if not source.exists():
            messagebox.showwarning(
                "Image Not Found",
                f"The image file was not found:\n{image_path}\n\nRecipe will be saved without image."
            )
            return None
        
        # Generate a unique filename to avoid conflicts
        file_ext = source.suffix
        unique_name = f"{uuid.uuid4().hex}{file_ext}"
        dest = self.images_dir / unique_name
        
        try:
            shutil.copy2(source, dest)
            return str(dest)
        except Exception as e:
            messagebox.showerror(
                "Image Copy Failed",
                f"Could not copy image to images folder:\n{str(e)}\n\nRecipe will be saved without image."
            )
            return None

    def _handle_add(self, data: RecipeFormData) -> None:
        # Copy image to images folder if provided
        final_image_path = None
        if data.image_path and data.image_path.strip():
            final_image_path = self._copy_image_to_folder(data.image_path)
        
        self.db.add_recipe(
            data.title,
            data.category,
            data.ingredients,
            data.instructions,
            final_image_path,
            data.tags if data.tags else None,
        )
        messagebox.showinfo("Recipe Added", "Your recipe was saved.")
        self.show_category(data.category)

    def _handle_edit(self, recipe_id: int, data: RecipeFormData) -> None:
        # Get existing recipe to check if image path changed
        existing_recipe = self.db.get_recipe(recipe_id)
        existing_image_path = existing_recipe.get("image_path") if existing_recipe else None
        
        # Copy image to images folder if a new image was provided
        final_image_path = existing_image_path  # Keep existing by default
        if data.image_path and data.image_path.strip():
            # Check if it's a new image (different from existing)
            if data.image_path != existing_image_path:
                final_image_path = self._copy_image_to_folder(data.image_path)
        elif not data.image_path or not data.image_path.strip():
            # Image path was cleared
            final_image_path = None
        
        self.db.update_recipe(
            recipe_id,
            data.title,
            data.category,
            data.ingredients,
            data.instructions,
            final_image_path,
            data.tags if data.tags else None,
        )
        messagebox.showinfo("Recipe Updated", "Changes were saved.")
        self.show_recipe_detail(recipe_id)

    def _delete_recipe(self, recipe_id: int) -> None:
        confirm = messagebox.askyesno(
            "Delete Recipe", "Are you sure you want to delete this recipe?"
        )
        if not confirm:
            return
        self.db.delete_recipe(recipe_id)
        messagebox.showinfo("Recipe Deleted", "Recipe removed successfully.")
        self.show_category(self.current_category)

    def _get_or_create_assistant(self) -> Optional[Any]:
        """Get or create the AI assistant, preferring local Ollama (free)."""
        if self.assistant is not None:
            return self.assistant
        
        try:
            # Prefer local LLM (Ollama) first — free, no API keys
            try:
                from local_llm_assistant import LocalLLMAssistant
                self.assistant = LocalLLMAssistant(database=self.db, model="llama3.2:3b")
                return self.assistant
            except Exception:
                # If Ollama not available, fall back to cloud options via prompt
                pass

            from recipe_assistant import RecipeAssistant  # type: ignore

            # Try environment keys for cloud providers (if user wants)
            import os
            openai_key = os.getenv("OPENAI_API_KEY")
            anthropic_key = os.getenv("ANTHROPIC_API_KEY")

            if openai_key:
                try:
                    self.assistant = RecipeAssistant(
                        database=self.db,
                        provider="openai",
                        api_key=openai_key,
                    )
                    return self.assistant
                except Exception:
                    pass

            if anthropic_key:
                try:
                    self.assistant = RecipeAssistant(
                        database=self.db,
                        provider="anthropic",
                        api_key=anthropic_key,
                    )
                    return self.assistant
                except Exception:
                    pass

            # If nothing worked, prompt user (still defaults to local)
            return self._prompt_for_api_key()

        except ImportError:
            return None
    
    def _prompt_for_api_key(self) -> Optional[Any]:
        """Prompt user to configure API key."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Configure AI Assistant")
        dialog.geometry("500x300")
        dialog.transient(self.root)
        dialog.grab_set()
        
        result = {"assistant": None, "cancelled": False}
        
        ttk.Label(
            dialog,
            text="AI Assistant Setup",
            font=("Segoe UI", 14, "bold"),
        ).pack(pady=10)
        
        ttk.Label(
            dialog,
            text="Choose your LLM provider and enter your API key:",
            wraplength=450,
        ).pack(pady=5)
        
        provider_var = tk.StringVar(value="local")
        ttk.Radiobutton(
            dialog,
            text="OpenAI (GPT-4o-mini) - Recommended (~$1-5/month)",
            variable=provider_var,
            value="openai",
        ).pack(anchor=tk.W, padx=20, pady=5)
        
        ttk.Radiobutton(
            dialog,
            text="Anthropic (Claude) - Paid",
            variable=provider_var,
            value="anthropic",
        ).pack(anchor=tk.W, padx=20, pady=5)
        
        ttk.Radiobutton(
            dialog,
            text="Local LLM (Ollama) - 100% FREE (requires Ollama installed)",
            variable=provider_var,
            value="local",
        ).pack(anchor=tk.W, padx=20, pady=5)
        
        api_key_frame = ttk.Frame(dialog)
        api_key_frame.pack(padx=20, pady=(10, 5), fill=tk.X)
        
        ttk.Label(api_key_frame, text="API Key:").pack(anchor=tk.W, pady=(0, 2))
        
        api_key_var = tk.StringVar()
        api_key_entry = ttk.Entry(api_key_frame, textvariable=api_key_var, width=50, show="*")
        api_key_entry.pack(fill=tk.X)
        
        api_key_info = ttk.Label(
            dialog,
            text="Get your key at: platform.openai.com (OpenAI) or console.anthropic.com (Anthropic)\n"
                 "Note: Local LLM (Ollama) doesn't require an API key - it's 100% free!",
            font=("Segoe UI", 8),
            foreground="gray",
            wraplength=450,
        )
        api_key_info.pack(pady=5)
        
        def update_api_key_visibility(*args):
            if provider_var.get() == "local":
                api_key_entry.config(state=tk.DISABLED)
                api_key_info.config(
                    text="Local LLM (Ollama) is 100% FREE - no API key needed!\n"
                         "Make sure Ollama is installed and running."
                )
            else:
                api_key_entry.config(state=tk.NORMAL)
                if provider_var.get() == "openai":
                    api_key_info.config(
                        text="Get your key at: platform.openai.com\n"
                             "Cost: ~$1-5/month for regular use (very affordable!)"
                    )
                else:
                    api_key_info.config(
                        text="Get your key at: console.anthropic.com"
                    )
        
        provider_var.trace("w", update_api_key_visibility)
        update_api_key_visibility()
        
        def save_and_connect():
            provider = provider_var.get()
            api_key = api_key_var.get().strip()
            
            if provider == "local":
                # Local LLM doesn't need API key
                try:
                    from local_llm_assistant import LocalLLMAssistant
                    result["assistant"] = LocalLLMAssistant(
                        database=self.db,
                        model="llama3.2:3b",  # Default model
                    )
                    self.assistant = result["assistant"]
                    dialog.destroy()
                except Exception as e:
                    messagebox.showerror(
                        "Error",
                        f"Failed to connect to Ollama:\n{str(e)}\n\n"
                        "Make sure Ollama is installed and running:\n"
                        "1. Install from https://ollama.com\n"
                        "2. Start: ollama serve\n"
                        "3. Pull model: ollama pull llama3.2:3b"
                    )
            else:
                # Cloud providers need API key
                if not api_key:
                    messagebox.showerror("Error", "Please enter an API key.")
                    return
                
                try:
                    from recipe_assistant import RecipeAssistant
                    result["assistant"] = RecipeAssistant(
                        database=self.db,
                        provider=provider,
                        api_key=api_key,
                    )
                    self.assistant = result["assistant"]
                    dialog.destroy()
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to connect: {str(e)}")
        
        def cancel():
            result["cancelled"] = True
            dialog.destroy()
        
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(pady=20)
        
        ttk.Button(btn_frame, text="Cancel", command=cancel).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Connect", command=save_and_connect).pack(side=tk.LEFT, padx=5)
        
        api_key_entry.focus_set()
        dialog.wait_window()
        
        if result["cancelled"]:
            return None
        
        return result["assistant"]
    
    def show_chat(self) -> None:
        """Display the AI assistant chat interface."""
        self.current_category = None
        self._clear_content()
        
        ttk.Label(
            self.content_frame,
            text="🤖 AI Recipe Assistant",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor=tk.W, pady=(0, 10))
        
        ttk.Label(
            self.content_frame,
            text="I can help you with meal planning, recipe recommendations, and cooking advice. Try:",
            wraplength=600,
        ).pack(anchor=tk.W, pady=(0, 5))
        
        examples_frame = ttk.Frame(self.content_frame)
        examples_frame.pack(anchor=tk.W, pady=(0, 10))
        
        examples = [
            "• \"Create a meal plan for 3 days with vegetarian options\"",
            "• \"Find recipes with chicken\"",
            "• \"Plan my meals for the week focusing on quick recipes\"",
            "• \"What are some healthy breakfast ideas?\"",
            "• \"Help me plan dinner for tonight\"",
        ]
        for example in examples:
            ttk.Label(
                examples_frame,
                text=example,
                font=("Segoe UI", 9),
                foreground="gray",
            ).pack(anchor=tk.W)
        
        # Main container for chat and calendar (side by side)
        main_split = ttk.Frame(self.content_frame)
        main_split.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Chat display area (left side)
        chat_container = ttk.Frame(main_split)
        chat_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        # Create scrollable text widget for chat history
        scroll_frame = ttk.Frame(chat_container)
        scroll_frame.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(scroll_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        chat_display = tk.Text(
            scroll_frame,
            wrap=tk.WORD,
            state=tk.DISABLED,
            yscrollcommand=scrollbar.set,
            font=("Segoe UI", 10),
            bg="#f5f5f5",
            padx=10,
            pady=10,
        )
        chat_display.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=chat_display.yview)
        
        # Calendar view container (right side, initially hidden)
        calendar_container = ttk.Frame(main_split)
        calendar_container.pack(side=tk.RIGHT, fill=tk.BOTH, expand=False, padx=(5, 0))
        calendar_container.pack_forget()  # Hide initially
        
        # Store references
        self.chat_calendar_container = calendar_container
        self.chat_main_split = main_split

        # Initialize assistant
        assistant = self._get_or_create_assistant()
        
        # Welcome message
        if assistant:
            welcome_msg = (
                "Hi! I'm your AI Recipe Assistant. I can help you with:\n\n"
                "🍽️ **Meal Planning**: Create customized meal plans based on your preferences\n"
                "🔍 **Recipe Discovery**: Find recipes using natural language\n"
                "💡 **Cooking Advice**: Get tips and suggestions\n"
                "📝 **Recipe Questions**: Ask about ingredients, substitutions, and more\n\n"
                "Just ask me anything about your recipes or meal planning!"
            )
        else:
            welcome_msg = (
                "AI Assistant is not configured. Please set up your API key.\n\n"
                "Install: pip install openai (or anthropic)\n"
                "Then configure your API key when prompted."
            )
        
        self._add_chat_message(chat_display, "assistant", welcome_msg)
        
        # Results area (initially hidden, will be shown when results are available)
        results_container = ttk.Frame(self.content_frame)
        # Don't pack initially - will be packed when results are shown
        
        # Input area
        input_frame = ttk.Frame(self.content_frame)
        input_frame.pack(fill=tk.X, pady=(0, 10))
        
        query_var = tk.StringVar()
        query_entry = ttk.Entry(
            input_frame,
            textvariable=query_var,
            font=("Segoe UI", 10),
        )
        query_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        
        def send_query():
            query = query_var.get().strip()
            if not query:
                return
            
            # Add user message to chat
            self._add_chat_message(chat_display, "user", query)
            query_var.set("")
            
            # Disable input while processing
            query_entry.config(state=tk.DISABLED)
            
            try:
                # Get or create assistant
                current_assistant = self._get_or_create_assistant()
                
                if not current_assistant:
                    self._add_chat_message(
                        chat_display,
                        "assistant",
                        "AI Assistant is not configured.\n\n"
                        "Options:\n"
                        "1. Paid: pip install openai (then configure API key)\n"
                        "2. Free: Install Ollama from https://ollama.com (no API key needed!)"
                    )
                    query_entry.config(state=tk.NORMAL)
                    chat_display.see(tk.END)
                    return
                
                # Show thinking indicator
                thinking_id = None
                def show_thinking():
                    nonlocal thinking_id
                    chat_display.config(state=tk.NORMAL)
                    thinking_id = chat_display.index(tk.END + "-1c")
                    chat_display.insert(tk.END, "Assistant: Thinking...\n\n")
                    chat_display.config(state=tk.DISABLED)
                    chat_display.see(tk.END)
                    self.root.update()
                
                show_thinking()
                
                # Ensure embeddings are ready
                try:
                    from embedding_search import EmbeddingSearcher
                    searcher = EmbeddingSearcher(self.db.db_path)
                    if searcher.is_available():
                        all_recipes = self.db.list_recipes()
                        missing_ids = searcher.get_recipes_without_embeddings()
                        if missing_ids:
                            # Generate embeddings in background (quick check)
                            if len(missing_ids) <= 20:  # Only if not too many
                                searcher.generate_embeddings_for_all(all_recipes)
                except Exception:
                    pass  # Continue even if embeddings not available
                
                # Get response from assistant
                response = current_assistant.chat(query)
                
                # Remove thinking indicator
                if thinking_id:
                    chat_display.config(state=tk.NORMAL)
                    chat_display.delete(thinking_id, tk.END)
                    chat_display.config(state=tk.DISABLED)
                
                # Check if this is a meal plan response and extract structured data
                meal_plan_data = None
                days_count = 7
                
                # Try to get meal plan from assistant's last_meal_plan attribute
                if hasattr(current_assistant, 'last_meal_plan') and current_assistant.last_meal_plan:
                    meal_plan_data = current_assistant.last_meal_plan
                    if meal_plan_data:
                        days_count = len(meal_plan_data)
                elif "meal plan" in response.lower() or "day" in response.lower():
                    # Fallback: try to extract from response text
                    meal_plan_data = self._extract_meal_plan_from_response(response, current_assistant)
                    if meal_plan_data:
                        days_count = len(meal_plan_data)
                
                # Display assistant response
                self._add_chat_message(chat_display, "assistant", response)
                
                if meal_plan_data:
                    # Store meal plan
                    self.current_meal_plan = meal_plan_data
                    self.current_meal_plan_days = days_count
                    
                    # Show calendar view next to chat
                    calendar_container = getattr(self, 'chat_calendar_container', None)
                    if calendar_container:
                        self._show_chat_calendar_view(calendar_container, meal_plan_data, days_count)
                
                # Display assistant response
                self._add_chat_message(chat_display, "assistant", response)
                
                # Check if response mentions specific recipes and show them
                # This is a simple heuristic - can be improved
                if "recipe" in response.lower() or any(cat in response.lower() for cat in ["Breakfast", "Lunch", "Dinner", "Snacks"]):
                    # Try to extract recipe mentions and show them
                    try:
                        # Simple search for mentioned recipes
                        search_results = self.db.search_recipes_semantic(query, threshold=0.3, top_k=5)
                        if search_results:
                            self._show_chat_results(results_container, search_results)
                            if not results_container.winfo_ismapped():
                                results_container.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
                    except Exception:
                        pass
                
            except Exception as e:
                # Remove thinking indicator if still showing
                if 'thinking_id' in locals() and thinking_id:
                    try:
                        chat_display.config(state=tk.NORMAL)
                        chat_display.delete(thinking_id, tk.END)
                        chat_display.config(state=tk.DISABLED)
                    except Exception:
                        pass
                
                self._add_chat_message(
                    chat_display,
                    "assistant",
                    f"Sorry, I encountered an error: {str(e)}\n\n"
                    "Make sure your API key is configured correctly and you have an active internet connection."
                )
            finally:
                query_entry.config(state=tk.NORMAL)
                query_entry.focus_set()
                chat_display.see(tk.END)
        
        ttk.Button(
            input_frame,
            text="Send",
            command=send_query,
            width=15,
        ).pack(side=tk.RIGHT)
        
        # Bind Enter key to send
        query_entry.bind("<Return>", lambda e: send_query())
        query_entry.focus_set()
        
        # Store references for later use
        self.chat_display = chat_display
        self.query_entry = query_entry
        self.chat_results_container = results_container
    
    def _add_chat_message(self, chat_display: tk.Text, role: str, message: str) -> None:
        """Add a message to the chat display."""
        chat_display.config(state=tk.NORMAL)
        
        if role == "user":
            prefix = "You: "
            tag = "user"
        else:
            prefix = "Assistant: "
            tag = "assistant"
        
        chat_display.insert(tk.END, prefix, tag)
        chat_display.insert(tk.END, message + "\n\n", tag)
        
        # Configure tags for styling
        chat_display.tag_config("user", foreground="#0066cc", font=("Segoe UI", 10, "bold"))
        chat_display.tag_config("assistant", foreground="#333333", font=("Segoe UI", 10))
        
        chat_display.config(state=tk.DISABLED)
    
    def _show_chat_results(self, results_container: ttk.Frame, results: list) -> None:
        """Display search results in a selectable format below the chat."""
        # Clear existing results
        for widget in results_container.winfo_children():
            widget.destroy()
        
        ttk.Label(
            results_container,
            text="Search Results",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor=tk.W, pady=(5, 5))
        
        # Create treeview for results
        columns = ("title", "category")
        tree = ttk.Treeview(
            results_container,
            columns=columns,
            show="headings",
            height=min(len(results), 10),
        )
        tree.heading("title", text="Title")
        tree.heading("category", text="Category")
        tree.column("title", width=400)
        tree.column("category", width=150)
        
        for recipe in results:
            tree.insert("", tk.END, iid=str(recipe["id"]), values=(recipe["title"], recipe["category"]))
        
        tree.pack(fill=tk.BOTH, expand=True)
        tree.bind("<Double-1>", lambda event: self._open_selected_recipe(tree))
        
        # Buttons
        btn_container = ttk.Frame(results_container)
        btn_container.pack(anchor=tk.E, pady=5)
        
        ttk.Button(
            btn_container,
            text="View Selected Recipe",
            command=lambda: self._open_selected_recipe(tree),
        ).pack(side=tk.LEFT, padx=5)

    def _browse_image(self, image_var: tk.StringVar) -> None:
        file_path = filedialog.askopenfilename(
            title="Select Image",
            filetypes=(
                ("Image files", "*.png *.gif *.jpg *.jpeg"),
                ("All files", "*.*"),
            ),
        )
        if file_path:
            image_var.set(file_path)

    def _extract_meal_plan_from_response(self, response: str, assistant) -> Optional[List[Dict]]:
        """Extract structured meal plan data from assistant response.
        
        Tries to get meal plan from assistant's internal state if available.
        """
        # Try to get meal plan from assistant's last tool call result
        if hasattr(assistant, 'last_meal_plan'):
            return assistant.last_meal_plan
        
        # Try to parse from response text (fallback)
        # Look for patterns like "Day 1:", "Breakfast: Recipe Name"
        import re
        meal_plan = []
        current_day = None
        
        lines = response.split('\n')
        for line in lines:
            # Match "Day X:"
            day_match = re.match(r'Day\s+(\d+):', line, re.IGNORECASE)
            if day_match:
                day_num = int(day_match.group(1))
                if current_day:
                    meal_plan.append(current_day)
                current_day = {"day": day_num, "meals": {}}
            elif current_day:
                # Match meal type and recipe
                meal_match = re.match(r'\s*(Breakfast|Lunch|Dinner|Snacks):\s*(.+)', line, re.IGNORECASE)
                if meal_match:
                    meal_type = meal_match.group(1).capitalize()
                    recipe_name = meal_match.group(2).strip()
                    if recipe_name and recipe_name != "No recipe assigned":
                        # Try to find recipe by name
                        all_recipes = self.db.list_recipes()
                        recipe = next((r for r in all_recipes if r["title"] == recipe_name), None)
                        if recipe:
                            current_day["meals"][meal_type] = {
                                "title": recipe["title"],
                                "id": recipe["id"],
                                "category": recipe.get("category", meal_type)
                            }
        
        if current_day:
            meal_plan.append(current_day)
        
        return meal_plan if meal_plan else None

    def _show_chat_calendar_view(self, container: ttk.Frame, meal_plan_data: List[Dict], days: int) -> None:
        """Display calendar view in the chat interface container."""
        # Clear existing calendar widgets
        for widget in container.winfo_children():
            widget.destroy()
        
        # Show the container
        container.pack(side=tk.RIGHT, fill=tk.BOTH, expand=False, padx=(5, 0))
        container.config(width=400)  # Set fixed width for calendar
        
        # Title
        ttk.Label(
            container,
            text="📅 Meal Plan Calendar",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor=tk.W, pady=(0, 5))
        
        # Scrollable calendar area
        canvas_frame = ttk.Frame(container)
        canvas_frame.pack(fill=tk.BOTH, expand=True)
        
        canvas = tk.Canvas(canvas_frame, bg="white", width=380)
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.chat_calendar_images = []
        
        MEALS = ["Breakfast", "Lunch", "Dinner"]
        
        # Header row
        header_frame = ttk.Frame(scrollable_frame, padding=(5, 5))
        header_frame.grid(row=0, column=0, sticky="nsew")
        ttk.Label(header_frame, text="", width=12).grid(row=0, column=0, padx=2, pady=2)
        for d in range(1, days + 1):
            ttk.Label(
                header_frame,
                text=f"Day {d}",
                font=("Segoe UI", 9, "bold"),
                padding=(2, 2),
            ).grid(row=0, column=d, padx=2, pady=2)
        
        # Prepare meal plan mapping
        meal_plan_map = {}
        for meal_type in MEALS:
            meal_plan_map[meal_type] = {}
            for day_plan in meal_plan_data:
                day_num = day_plan.get("day", 1)
                meals = day_plan.get("meals", {})
                meal_data = meals.get(meal_type)
                if meal_data:
                    if isinstance(meal_data, dict):
                        recipe_id = meal_data.get("id")
                        if recipe_id:
                            recipe = self.db.get_recipe(recipe_id)
                            if recipe:
                                meal_plan_map[meal_type][day_num - 1] = recipe
                    elif isinstance(meal_data, str) and meal_data != "No recipe available":
                        all_recipes = self.db.list_recipes()
                        recipe = next((r for r in all_recipes if r["title"] == meal_data), None)
                        if recipe:
                            meal_plan_map[meal_type][day_num - 1] = recipe
        
        # Grid rows: meals; columns: days
        for r_idx, meal_type in enumerate(MEALS, start=1):
            ttk.Label(
                header_frame,
                text=meal_type,
                font=("Segoe UI", 9, "bold"),
                padding=(2, 2),
            ).grid(row=r_idx, column=0, padx=2, pady=3, sticky="w")
            
            for d in range(1, days + 1):
                cell = ttk.Frame(header_frame, relief=tk.RIDGE, padding=4)
                cell.grid(row=r_idx, column=d, padx=2, pady=2, sticky="nsew")
                
                recipe = meal_plan_map.get(meal_type, {}).get(d - 1)
                
                if recipe:
                    title = recipe["title"]
                    # Truncate long titles
                    if len(title) > 15:
                        title = title[:12] + "..."
                    ttk.Label(
                        cell,
                        text=title,
                        font=("Segoe UI", 8, "bold"),
                        wraplength=80,
                        justify=tk.LEFT,
                    ).pack(anchor=tk.W)
                    
                    if recipe.get("image_path"):
                        thumb = self._load_thumbnail(Path(recipe["image_path"]), 60)
                        if thumb:
                            img_label = ttk.Label(cell, image=thumb, cursor="hand2")
                            img_label.image = thumb
                            self.chat_calendar_images.append(thumb)
                            img_label.pack(anchor=tk.W, pady=2)
                            img_label.bind("<Button-1>", lambda e, rid=recipe["id"]: self.show_recipe_detail(rid))
                    
                    ttk.Button(
                        cell,
                        text="View",
                        command=lambda rid=recipe["id"]: self.show_recipe_detail(rid),
                        width=8,
                    ).pack(anchor=tk.W, pady=(2, 0))
                else:
                    ttk.Label(
                        cell,
                        text="---",
                        font=("Segoe UI", 8),
                        foreground="gray",
                    ).pack(anchor=tk.W)
        
        # Make columns stretch
        for d in range(days + 1):
            header_frame.columnconfigure(d, weight=1)
        for r in range(len(MEALS) + 1):
            header_frame.rowconfigure(r, weight=1)
        
        # Update canvas scroll region
        canvas.update_idletasks()
        canvas.configure(scrollregion=canvas.bbox("all"))


def run_app(database: RecipeDB) -> None:
    root = tk.Tk()
    # Keep styles minimal, but ensure ttk is initialized.
    ttk.Style(root)
    RecipeApp(root, database)
    root.mainloop()


