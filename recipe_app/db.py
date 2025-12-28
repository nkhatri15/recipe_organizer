"""
Database layer for the Simple Recipe Organizer application.
Handles initialization, CRUD operations, and sample data seeding.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DB_FILENAME = "recipes.db"


class RecipeDB:
    """Wrapper around SQLite3 for recipe storage."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._ensure_database()

    def _ensure_database(self) -> None:
        """Create the database file, table, and seed data on first run."""
        with self._connect() as conn:
            self._create_table(conn)
            # Remove legacy sample recipes if they exist
            self._remove_sample_data(conn)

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
                image_path TEXT,
                tags TEXT
            )
            """
        )
        conn.commit()
        # Add tags column if it doesn't exist (for existing databases)
        try:
            conn.execute("ALTER TABLE recipes ADD COLUMN tags TEXT")
            conn.commit()
        except sqlite3.OperationalError:
            # Column already exists, ignore
            pass

    @staticmethod
    def _remove_sample_data(conn: sqlite3.Connection) -> None:
        """Remove legacy seed/sample recipes if present."""
        sample_titles = (
            "Fluffy Pancakes",
            "Grilled Chicken Salad",
            "Fruit & Nut Trail Mix",
            "One-Pot Pasta",
        )
        conn.execute(
            f"DELETE FROM recipes WHERE title IN ({','.join('?' for _ in sample_titles)})",
            sample_titles,
        )
        conn.commit()

    def list_recipes(self, category: Optional[str] = None, tags_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        List recipes, optionally filtered by category or tags.
        
        Args:
            category: Optional category to filter by
            tags_filter: Optional comma-separated tags to filter by (recipes must contain at least one)
        
        Returns:
            List of recipe dictionaries
        """
        query = "SELECT * FROM recipes"
        conditions = []
        params: Tuple[Any, ...] = ()
        
        if category:
            conditions.append("category = ?")
            params = (category,)
        
        if tags_filter:
            # Split tags and create a condition that matches any tag
            tag_list = [tag.strip() for tag in tags_filter.split(",") if tag.strip()]
            if tag_list:
                # Use LIKE to match tags (tags are stored as comma-separated)
                tag_conditions = " OR ".join("tags LIKE ?" for _ in tag_list)
                conditions.append(f"({tag_conditions})")
                # Add % wildcards for LIKE matching
                tag_params = tuple(f"%{tag}%" for tag in tag_list)
                params = params + tag_params
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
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
        tags: Optional[str] = None,
    ) -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO recipes (title, category, ingredients, instructions, image_path, tags)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (title, category, ingredients, instructions, image_path, tags),
            )
            conn.commit()
            recipe_id = int(cursor.lastrowid)
        
        # Generate embedding for the new recipe
        self._generate_recipe_embedding(recipe_id, title, ingredients, instructions)
        
        return recipe_id

    def update_recipe(
        self,
        recipe_id: int,
        title: str,
        category: str,
        ingredients: str,
        instructions: str,
        image_path: Optional[str],
        tags: Optional[str] = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE recipes
                SET title = ?, category = ?, ingredients = ?, instructions = ?, image_path = ?, tags = ?
                WHERE id = ?
                """,
                (title, category, ingredients, instructions, image_path, tags, recipe_id),
            )
            conn.commit()
        
        # Regenerate embedding for the updated recipe
        self._generate_recipe_embedding(recipe_id, title, ingredients, instructions)

    def delete_recipe(self, recipe_id: int) -> None:
        # Delete embedding first (if it exists)
        self._delete_recipe_embedding(recipe_id)
        
        with self._connect() as conn:
            conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
            conn.commit()
    
    def _generate_recipe_embedding(self, recipe_id: int, title: str, ingredients: str, instructions: str) -> None:
        """Generate and store embedding for a recipe (silently fails if embeddings not available)."""
        try:
            from embedding_search import EmbeddingSearcher, EmbeddingSearchError
            
            searcher = EmbeddingSearcher(self.db_path)
            if searcher.is_available():
                searcher.update_recipe_embedding(recipe_id, title, ingredients, instructions)
        except Exception:
            # Silently fail - embeddings are optional
            pass
    
    def _delete_recipe_embedding(self, recipe_id: int) -> None:
        """Delete embedding for a recipe (silently fails if embeddings not available)."""
        try:
            from embedding_search import EmbeddingSearcher
            
            searcher = EmbeddingSearcher(self.db_path)
            if searcher.is_available():
                searcher.delete_recipe_embedding(recipe_id)
        except Exception:
            # Silently fail - embeddings are optional
            pass

    def search_recipes_semantic(
        self,
        query: str,
        threshold: float = 0.3,
        top_k: int = 20,
        category_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search recipes using semantic embeddings.
        
        Args:
            query: Natural language search query
            threshold: Minimum similarity score (0.0 to 1.0)
            top_k: Maximum number of results
            category_filter: Optional category to filter by
        
        Returns:
            List of matching recipes, sorted by relevance
        """
        try:
            from embedding_search import EmbeddingSearcher, EmbeddingSearchError
            
            searcher = EmbeddingSearcher(self.db_path)
            
            if not searcher.is_available():
                return []
            
            # Perform semantic search
            results = searcher.search_semantic(
                query=query,
                threshold=threshold,
                top_k=top_k,
                category_filter=category_filter,
            )
            
            # Get full recipe data for matched IDs
            recipe_ids = [recipe_id for recipe_id, _ in results]
            if not recipe_ids:
                return []
            
            # Fetch recipes in order of similarity
            recipes_by_id = {}
            with self._connect() as conn:
                placeholders = ",".join("?" * len(recipe_ids))
                rows = conn.execute(
                    f"SELECT * FROM recipes WHERE id IN ({placeholders})",
                    recipe_ids,
                ).fetchall()
                recipes_by_id = {row["id"]: dict(row) for row in rows}
            
            # Return recipes in order of similarity score
            results_list = []
            for recipe_id, score in results:
                if recipe_id in recipes_by_id:
                    recipe = recipes_by_id[recipe_id]
                    recipe["_similarity_score"] = score  # Store score for display
                    results_list.append(recipe)
            
            return results_list
            
        except ImportError:
            # Embeddings not available
            return []
        except Exception as e:
            print(f"Warning: Semantic search failed: {e}")
            return []


def get_db_path() -> Path:
    """Return the path to the SQLite database in the project directory."""
    return Path(__file__).resolve().parent / DB_FILENAME


def get_database() -> RecipeDB:
    """Convenience helper to build a RecipeDB pointing at the project database file."""
    return RecipeDB(get_db_path())


