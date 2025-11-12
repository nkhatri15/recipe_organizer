"""
Database layer for the Simple Recipe Organizer application.
Handles initialization, CRUD operations, and sample data seeding.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DB_FILENAME = "recipes.db"
SAMPLE_RECIPES: Tuple[Tuple[str, str, str, str, Optional[str]], ...] = (
    (
        "Fluffy Pancakes",
        "Breakfast",
        "1 cup flour\n2 tbsp sugar\n1 cup milk\n1 egg\n1 tsp baking powder",
        "1. Mix dry ingredients.\n2. Whisk in milk and egg.\n3. Cook on a greased skillet until golden.",
        None,
    ),
    (
        "Grilled Chicken Salad",
        "Lunch",
        "2 cups mixed greens\n1 grilled chicken breast\nCherry tomatoes\nCucumber\nDressing of choice",
        "1. Grill and slice chicken.\n2. Toss greens with veggies.\n3. Top with chicken and drizzle dressing.",
        None,
    ),
    (
        "Fruit & Nut Trail Mix",
        "Snacks",
        "1 cup almonds\n1/2 cup raisins\n1/2 cup dried cranberries\n1/4 cup dark chocolate chips",
        "Combine all ingredients in a bowl and store in an airtight container.",
        None,
    ),
    (
        "One-Pot Pasta",
        "Dinner",
        "200g spaghetti\n2 cups vegetable broth\n1 cup marinara sauce\n1/2 onion, sliced\n1 cup mushrooms",
        "1. Add all ingredients to a pot.\n2. Simmer 12 minutes, stirring occasionally.\n3. Serve hot.",
        None,
    ),
)


class RecipeDB:
    """Wrapper around SQLite3 for recipe storage."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._ensure_database()

    def _ensure_database(self) -> None:
        """Create the database file, table, and seed data on first run."""
        init_needed = not self.db_path.exists()
        with self._connect() as conn:
            self._create_table(conn)
            if init_needed:
                self._seed_sample_data(conn)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _create_table(conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                ingredients TEXT NOT NULL,
                instructions TEXT NOT NULL,
                image_path TEXT
            )
            """
        )
        conn.commit()

    @staticmethod
    def _seed_sample_data(conn: sqlite3.Connection) -> None:
        existing = conn.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
        if existing:
            return
        conn.executemany(
            """
            INSERT INTO recipes (title, category, ingredients, instructions, image_path)
            VALUES (?, ?, ?, ?, ?)
            """,
            SAMPLE_RECIPES,
        )
        conn.commit()

    def list_recipes(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        query = "SELECT * FROM recipes"
        params: Tuple[Any, ...] = ()
        if category:
            query += " WHERE category = ? ORDER BY title"
            params = (category,)
        else:
            query += " ORDER BY category, title"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def get_recipe(self, recipe_id: int) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM recipes WHERE id = ?", (recipe_id,)
            ).fetchone()
        return dict(row) if row else None

    def add_recipe(
        self,
        title: str,
        category: str,
        ingredients: str,
        instructions: str,
        image_path: Optional[str],
    ) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO recipes (title, category, ingredients, instructions, image_path)
                VALUES (?, ?, ?, ?, ?)
                """,
                (title, category, ingredients, instructions, image_path),
            )
            conn.commit()
            return int(cursor.lastrowid)

    def update_recipe(
        self,
        recipe_id: int,
        title: str,
        category: str,
        ingredients: str,
        instructions: str,
        image_path: Optional[str],
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE recipes
                SET title = ?, category = ?, ingredients = ?, instructions = ?, image_path = ?
                WHERE id = ?
                """,
                (title, category, ingredients, instructions, image_path, recipe_id),
            )
            conn.commit()

    def delete_recipe(self, recipe_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
            conn.commit()


def get_db_path() -> Path:
    """Return the path to the SQLite database in the project directory."""
    return Path(__file__).resolve().parent / DB_FILENAME


def get_database() -> RecipeDB:
    """Convenience helper to build a RecipeDB pointing at the project database file."""
    return RecipeDB(get_db_path())


