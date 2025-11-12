"""
Tkinter UI for the Simple Recipe Organizer application.
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Dict, Optional

from db import RecipeDB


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

        ttk.Button(
            self.content_frame,
            text="View Selected",
            command=lambda: self._open_selected_recipe(tree),
        ).pack(anchor=tk.E, pady=5)

    def _open_selected_recipe(self, tree: ttk.Treeview) -> None:
        selection = tree.selection()
        if not selection:
            messagebox.showinfo("Select Recipe", "Please choose a recipe to view.")
            return
        recipe_id = int(selection[0])
        self.show_recipe_detail(recipe_id)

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
        if not image_path.exists():
            ttk.Label(parent, text=f"Image not found: {image_path}").pack(anchor=tk.W)
            return
        try:
            self.loaded_image = tk.PhotoImage(file=str(image_path))
        except tk.TclError:
            ttk.Label(parent, text=f"Unable to load image: {image_path.name}").pack(
                anchor=tk.W
            )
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
        ttk.Button(
            btn_frame,
            text="Cancel",
            command=lambda: self.show_category(self.current_category),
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

    def _handle_add(self, data: RecipeFormData) -> None:
        self.db.add_recipe(
            data.title,
            data.category,
            data.ingredients,
            data.instructions,
            data.image_path or None,
        )
        messagebox.showinfo("Recipe Added", "Your recipe was saved.")
        self.show_category(data.category)

    def _handle_edit(self, recipe_id: int, data: RecipeFormData) -> None:
        self.db.update_recipe(
            recipe_id,
            data.title,
            data.category,
            data.ingredients,
            data.instructions,
            data.image_path or None,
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


