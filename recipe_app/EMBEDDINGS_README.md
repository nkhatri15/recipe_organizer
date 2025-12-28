# Embedding-Based Semantic Search

## Overview

The recipe app now uses **semantic search with embeddings** instead of simple text matching. This allows for much more intelligent recipe discovery based on meaning, not just exact word matches.

## How It Works

### 1. **Embedding Generation**
- When you add or update a recipe, the system automatically generates an embedding (vector representation) of the recipe's content
- Embeddings capture the semantic meaning of text, not just the words
- Stored in the `recipe_embeddings` table in the same database

### 2. **Database Structure**
```
recipes.db
├── recipes table (existing)
│   ├── id, title, category, ingredients, instructions, image_path
└── recipe_embeddings table (NEW)
    ├── recipe_id (foreign key to recipes.id)
    └── embedding (JSON string containing the vector)
```

### 3. **Search Process**
1. User enters a natural language query: "recipes with chicken"
2. System converts query to an embedding vector
3. Compares query embedding with all recipe embeddings
4. Calculates similarity scores (cosine similarity, 0.0 to 1.0)
5. Returns recipes ranked by relevance

## Installation

Install the required dependencies:

```bash
pip install sentence-transformers numpy
```

Or install all requirements:

```bash
pip install -r requirements.txt
```

**Note:** On first run, the model (~80MB) will be downloaded automatically.

## Features

### ✅ Automatic Embedding Generation
- **New recipes**: Embeddings generated automatically when added
- **Updated recipes**: Embeddings regenerated when recipe is edited
- **Existing recipes**: Embeddings generated on first search (one-time setup)

### ✅ Semantic Understanding
- Finds synonyms: "chicken" → also finds "poultry", "hen"
- Understands context: "quick meals" finds fast recipes
- Handles variations: "wrap" finds "wraps", "wrapped"
- Conceptual queries: "healthy vegetarian options"

### ✅ Smart Search
- Returns results ranked by relevance (similarity score)
- Configurable threshold (minimum similarity)
- Fast vector comparison

## Example Queries

| Query | What It Finds |
|-------|--------------|
| "give me all recipes which is of type wraps" | Recipes with "wrap", "wraps", "burrito", "roll" in title/ingredients |
| "recipes with chicken" | "Grilled Chicken", "Poultry Pasta", "Roasted Hen" |
| "quick healthy meals" | Fast recipes that are nutritious |
| "vegetarian pasta dishes" | Meat-free pasta recipes |
| "show me breakfast recipes" | All breakfast category recipes |

## Performance

- **First-time setup**: ~0.1-0.5 seconds per recipe to generate embeddings
- **Search speed**: Milliseconds for semantic search
- **Storage**: ~1.5KB per recipe embedding

## Technical Details

- **Model**: `all-MiniLM-L6-v2` (384 dimensions)
- **Library**: `sentence-transformers`
- **Similarity metric**: Cosine similarity
- **Storage**: JSON strings in SQLite (simple and effective)

## What Happens When...

### You Add a New Recipe
1. Recipe saved to `recipes` table
2. Embedding automatically generated
3. Embedding stored in `recipe_embeddings` table
4. Recipe immediately searchable

### You Update a Recipe
1. Recipe updated in `recipes` table
2. Old embedding deleted
3. New embedding generated and stored
4. Search results reflect changes

### You Delete a Recipe
1. Recipe deleted from `recipes` table
2. Embedding automatically deleted (via CASCADE)

### You Search for the First Time
1. System checks for missing embeddings
2. Generates embeddings for all recipes without them
3. Shows progress during generation
4. Performs semantic search

## Troubleshooting

### "Embedding search is not available"
**Solution**: Install sentence-transformers:
```bash
pip install sentence-transformers
```

### Slow first search
**Normal behavior**: First search generates embeddings for existing recipes. Subsequent searches are fast.

### Model download fails
**Solution**: Check internet connection. The model (~80MB) downloads automatically on first use.

## Files

- `embedding_search.py` - Core embedding functionality
- `db.py` - Database integration (auto-generates embeddings)
- `ui.py` - Chat search interface
- `requirements.txt` - Dependencies

## Architecture

```
User Query
    ↓
EmbeddingSearcher.generate_embedding()
    ↓
Compare with stored recipe embeddings
    ↓
Calculate cosine similarity scores
    ↓
Rank by relevance
    ↓
Return top results
```

