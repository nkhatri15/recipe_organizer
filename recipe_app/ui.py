"""
Tkinter UI for the Simple Recipe Organizer application.
"""

from __future__ import annotations

import shutil
import tkinter as tk
import uuid
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from db import RecipeDB
from importer import RecipeImportError, fetch_recipe_from_url
from ocr_importer import OCRImportError, extract_recipe_from_image

# Try to import PIL for JPEG support
try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False


CATEGORIES = ("Breakfast", "Lunch", "Snacks", "Dinner")


@dataclass
class RecipeFormData:
    title: str = ""
    category: str = CATEGORIES[0]
    ingredients: str = ""
    instructions: str = ""
    image_path: str = ""


class RecipeApp:
    """Main Tkinter application controller."""

    def __init__(self, root: tk.Tk, database: RecipeDB) -> None:
        self.root = root
        self.db = database
        self.current_category: Optional[str] = None
        self.loaded_image: Optional[tk.PhotoImage] = None
        self.images_dir = Path(__file__).resolve().parent / "images"
        self.images_dir.mkdir(exist_ok=True)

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

        ttk.Separator(self.root).pack(fill=tk.X, padx=10, pady=5)

        self.content_frame = ttk.Frame(self.root, padding=10)
        self.content_frame.pack(fill=tk.BOTH, expand=True)

    def _clear_content(self) -> None:
        for child in self.content_frame.winfo_children():
            child.destroy()
        self.loaded_image = None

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


def run_app(database: RecipeDB) -> None:
    root = tk.Tk()
    # Keep styles minimal, but ensure ttk is initialized.
    ttk.Style(root)
    RecipeApp(root, database)
    root.mainloop()


