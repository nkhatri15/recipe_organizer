"""
Semantic search using embeddings for recipe search.
Uses sentence-transformers to convert text to vectors and perform similarity search.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Try to import sentence-transformers
try:
    from sentence_transformers import SentenceTransformer
    import numpy as np
    HAS_EMBEDDINGS = True
except ImportError:
    HAS_EMBEDDINGS = False
    SentenceTransformer = None  # type: ignore
    np = None  # type: ignore


EMBEDDINGS_TABLE = "recipe_embeddings"
MODEL_NAME = "all-MiniLM-L6-v2"  # Fast, lightweight model (~80MB)


class EmbeddingSearchError(Exception):
    """Raised when embedding operations fail."""
    pass


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """Calculate cosine similarity between two vectors."""
    if not HAS_EMBEDDINGS or np is None:
        raise EmbeddingSearchError("NumPy is required for cosine similarity. Install: pip install numpy")
    
    vec1_arr = np.array(vec1)
    vec2_arr = np.array(vec2)
    
    dot_product = np.dot(vec1_arr, vec2_arr)
    norm1 = np.linalg.norm(vec1_arr)
    norm2 = np.linalg.norm(vec2_arr)
    
    if norm1 == 0 or norm2 == 0:
        return 0.0
    
    return float(dot_product / (norm1 * norm2))


class EmbeddingSearcher:
    """Handles semantic search using embeddings."""
    
    def __init__(self, db_path: Path) -> None:
        """
        Initialize the embedding searcher.
        
        Args:
            db_path: Path to the SQLite database
        """
        self.db_path = db_path
        self.model: Optional[SentenceTransformer] = None
        self._initialize_model()
    
    def _initialize_model(self) -> None:
        """Initialize the sentence transformer model."""
        if not HAS_EMBEDDINGS:
            return
        
        try:
            self.model = SentenceTransformer(MODEL_NAME)
        except Exception as e:
            raise EmbeddingSearchError(
                f"Failed to load embedding model. Install with: pip install sentence-transformers\n"
                f"Error: {e}"
            )
    
    def is_available(self) -> bool:
        """Check if embedding search is available."""
        return HAS_EMBEDDINGS and self.model is not None
    
    def _connect(self) -> sqlite3.Connection:
        """Create a database connection."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def ensure_embeddings_table(self) -> None:
        """Create the embeddings table if it doesn't exist."""
        with self._connect() as conn:
            conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {EMBEDDINGS_TABLE} (
                    recipe_id INTEGER PRIMARY KEY,
                    embedding TEXT NOT NULL,
                    FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE CASCADE
                )
                """
            )
            conn.commit()
    
    def generate_embedding(self, text: str) -> List[float]:
        """Generate an embedding for the given text."""
        if not self.is_available() or self.model is None:
            raise EmbeddingSearchError("Embedding model is not available")
        
        if not text or not text.strip():
            raise EmbeddingSearchError("Cannot generate embedding for empty text")
        
        embedding = self.model.encode(text.strip(), convert_to_numpy=True)
        return embedding.tolist()
    
    def _embedding_to_json(self, embedding: List[float]) -> str:
        """Convert embedding vector to JSON string for storage."""
        return json.dumps(embedding)
    
    def _json_to_embedding(self, json_str: Optional[str]) -> Optional[List[float]]:
        """Convert JSON string to embedding vector."""
        if not json_str:
            return None
        try:
            return json.loads(json_str)
        except (json.JSONDecodeError, TypeError):
            return None
    
    def update_recipe_embedding(self, recipe_id: int, title: str, ingredients: str, instructions: str) -> None:
        """
        Generate and store embedding for a recipe.
        
        Args:
            recipe_id: ID of the recipe
            title: Recipe title
            ingredients: Recipe ingredients
            instructions: Recipe instructions
        """
        if not self.is_available():
            raise EmbeddingSearchError("Embedding model is not available")
        
        # Combine all recipe content for better semantic search
        full_text = f"{title}\n{ingredients}\n{instructions}"
        
        # Generate embedding
        embedding = self.generate_embedding(full_text)
        
        # Store in database
        self.ensure_embeddings_table()
        with self._connect() as conn:
            conn.execute(
                f"""
                INSERT OR REPLACE INTO {EMBEDDINGS_TABLE}
                (recipe_id, embedding)
                VALUES (?, ?)
                """,
                (recipe_id, self._embedding_to_json(embedding)),
            )
            conn.commit()
    
    def delete_recipe_embedding(self, recipe_id: int) -> None:
        """Delete embedding for a recipe."""
        self.ensure_embeddings_table()
        with self._connect() as conn:
            conn.execute(
                f"DELETE FROM {EMBEDDINGS_TABLE} WHERE recipe_id = ?",
                (recipe_id,),
            )
            conn.commit()
    
    def search_semantic(
        self,
        query: str,
        threshold: float = 0.3,
        top_k: int = 20,
        category_filter: Optional[str] = None,
    ) -> List[Tuple[int, float]]:
        """
        Perform semantic search and return recipe IDs with similarity scores.
        
        Args:
            query: Search query text
            threshold: Minimum similarity score (0.0 to 1.0)
            top_k: Maximum number of results to return
            category_filter: Optional category to filter by
        
        Returns:
            List of (recipe_id, similarity_score) tuples, sorted by score descending
        """
        if not self.is_available():
            raise EmbeddingSearchError("Embedding model is not available")
        
        if not query or not query.strip():
            return []
        
        # Generate query embedding
        query_emb = self.generate_embedding(query.strip())
        
        # Get all recipe embeddings (with optional category filter)
        self.ensure_embeddings_table()
        with self._connect() as conn:
            if category_filter:
                rows = conn.execute(
                    f"""
                    SELECT e.recipe_id, e.embedding
                    FROM {EMBEDDINGS_TABLE} e
                    JOIN recipes r ON e.recipe_id = r.id
                    WHERE r.category = ?
                    """,
                    (category_filter,),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"SELECT recipe_id, embedding FROM {EMBEDDINGS_TABLE}"
                ).fetchall()
        
        # Calculate similarities
        results: List[Tuple[int, float]] = []
        for row in rows:
            recipe_id = row[0]
            embedding_json = row[1]
            recipe_emb = self._json_to_embedding(embedding_json)
            
            if recipe_emb is None:
                continue
            
            similarity = cosine_similarity(query_emb, recipe_emb)
            
            if similarity >= threshold:
                results.append((recipe_id, similarity))
        
        # Sort by similarity (descending) and return top_k
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]
    
    def get_recipes_without_embeddings(self) -> List[int]:
        """Get list of recipe IDs that don't have embeddings yet."""
        self.ensure_embeddings_table()
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT r.id
                FROM recipes r
                LEFT JOIN recipe_embeddings e ON r.id = e.recipe_id
                WHERE e.recipe_id IS NULL
                """
            ).fetchall()
        return [row[0] for row in rows]
    
    def generate_embeddings_for_all(self, recipes: List[Dict[str, Any]], progress_callback=None) -> int:
        """
        Generate embeddings for all recipes that don't have them.
        
        Args:
            recipes: List of recipe dictionaries with id, title, ingredients, instructions
            progress_callback: Optional callback function(processed, total) for progress updates
        
        Returns:
            Number of embeddings generated
        """
        if not self.is_available():
            raise EmbeddingSearchError("Embedding model is not available")
        
        # Find recipes without embeddings
        missing_ids = set(self.get_recipes_without_embeddings())
        
        # Filter recipes to only those missing embeddings
        recipes_to_process = [
            r for r in recipes
            if r.get("id") in missing_ids
        ]
        
        total = len(recipes_to_process)
        processed = 0
        
        for recipe in recipes_to_process:
            recipe_id = recipe.get("id")
            title = recipe.get("title", "")
            ingredients = recipe.get("ingredients", "")
            instructions = recipe.get("instructions", "")
            
            try:
                self.update_recipe_embedding(recipe_id, title, ingredients, instructions)
                processed += 1
                
                if progress_callback:
                    progress_callback(processed, total)
            except Exception as e:
                print(f"Warning: Failed to generate embedding for recipe {recipe_id}: {e}")
        
        return processed

