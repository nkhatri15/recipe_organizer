"""
Utilities for importing recipe data from external web pages.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/118.0 Safari/537.36"
    )
}


class RecipeImportError(Exception):
    """Raised when a recipe page cannot be parsed."""


@dataclass
class ImportedRecipe:
    title: str = ""
    category: str = ""
    ingredients: str = ""
    instructions: str = ""
    nutrition: str = ""
    image_url: str = ""


def fetch_recipe_from_url(url: str, timeout: int = 15) -> ImportedRecipe:
    """Fetch and parse recipe information from the supplied URL."""
    try:
        response = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RecipeImportError(f"Unable to fetch recipe URL: {exc}") from exc

    soup = BeautifulSoup(response.text, "html.parser")
    base_url = response.url  # Get final URL after redirects
    
    recipe_data = _extract_recipe_from_json_ld(soup)
    if not recipe_data:
        recipe_data = _extract_recipe_from_microdata(soup)
    
    # If no structured metadata found, try HTML scraping
    if not recipe_data:
        recipe_data = _extract_recipe_from_html(soup, base_url)

    if not recipe_data:
        raise RecipeImportError(
            "Could not extract recipe information from the page. "
            "The page may not contain recognizable recipe content."
        )

    return _build_imported_recipe(recipe_data, soup)


def _extract_recipe_from_json_ld(soup: BeautifulSoup) -> Optional[Dict[str, Any]]:
    """Inspect JSON-LD script tags for Recipe definitions."""
    scripts = soup.find_all("script", type="application/ld+json")
    for script in scripts:
        try:
            data = json.loads(script.string or script.get_text())
        except (json.JSONDecodeError, TypeError):
            continue

        candidates: List[Dict[str, Any]] = []
        if isinstance(data, dict):
            candidates.extend(_flatten_json_ld_dict(data))
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    candidates.extend(_flatten_json_ld_dict(item))

        for candidate in candidates:
            types = candidate.get("@type")
            if not types:
                continue
            if isinstance(types, list):
                if "Recipe" in types:
                    return candidate
            elif types == "Recipe":
                return candidate
    return None


def _flatten_json_ld_dict(data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Return all nested dict entries including @graph elements."""
    results: List[Dict[str, Any]] = []
    if "@graph" in data and isinstance(data["@graph"], list):
        for node in data["@graph"]:
            if isinstance(node, dict):
                results.append(node)
    else:
        results.append(data)
    return results


def _extract_recipe_from_microdata(soup: BeautifulSoup) -> Optional[Dict[str, Any]]:
    """Fallback extraction from microdata attributes."""
    recipe_tag = soup.find(attrs={"itemtype": "http://schema.org/Recipe"})
    if not recipe_tag:
        return None

    data: Dict[str, Any] = {}
    name_tag = recipe_tag.find(attrs={"itemprop": "name"})
    if name_tag:
        data["name"] = name_tag.get_text(strip=True)

    category_tag = recipe_tag.find(attrs={"itemprop": "recipeCategory"})
    if category_tag:
        data["recipeCategory"] = category_tag.get_text(strip=True)

    ingredients_tags = recipe_tag.find_all(attrs={"itemprop": "recipeIngredient"})
    if ingredients_tags:
        data["recipeIngredient"] = [tag.get_text(" ", strip=True) for tag in ingredients_tags]

    instruction_tags = recipe_tag.find_all(attrs={"itemprop": "recipeInstructions"})
    if instruction_tags:
        data["recipeInstructions"] = [tag.get_text(" ", strip=True) for tag in instruction_tags]

    image_tag = recipe_tag.find(attrs={"itemprop": "image"})
    if image_tag:
        data["image"] = image_tag.get("src") or image_tag.get("content") or image_tag.get_text(strip=True)

    nutrition_tag = recipe_tag.find(attrs={"itemprop": "nutrition"})
    if nutrition_tag:
        nutrition_text = nutrition_tag.get_text(" ", strip=True)
        if nutrition_text:
            data["nutrition"] = {"text": nutrition_text}

    return data if data else None


def _extract_recipe_from_html(soup: BeautifulSoup, base_url: str = "") -> Optional[Dict[str, Any]]:
    """Extract recipe data by scraping HTML structure directly."""
    data: Dict[str, Any] = {}
    
    # Try to find title - look for h1, h2, or elements with recipe-related classes
    title = None
    title_selectors = [
        "h1.recipe-title", "h1.entry-title", "h1.post-title",
        "h1", "h2.recipe-title", "h2.entry-title"
    ]
    for selector in title_selectors:
        tag = soup.select_one(selector)
        if tag:
            title = tag.get_text(strip=True)
            if title and len(title) < 200:  # Reasonable title length
                break
    
    if not title and soup.title:
        title = soup.title.get_text(strip=True)
    
    if title:
        data["name"] = title
    
    # Try to find ingredients - look for lists with recipe-related classes
    ingredients = []
    ingredient_selectors = [
        ".ingredients", ".ingredient-list", ".recipe-ingredients",
        ".wprm-recipe-ingredients", ".recipe-ingredient",
        "[class*='ingredient']", "ul.ingredients", "ol.ingredients"
    ]
    
    for selector in ingredient_selectors:
        container = soup.select_one(selector)
        if container:
            # Look for list items
            items = container.find_all("li")
            if items:
                ingredients = [item.get_text(" ", strip=True) for item in items]
                break
            # Or look for divs/spans with ingredient text
            if not items:
                items = container.find_all(["div", "span", "p"])
                ingredients = [item.get_text(" ", strip=True) for item in items if item.get_text(strip=True)]
                if ingredients:
                    break
    
    if ingredients:
        data["recipeIngredient"] = ingredients
    
    # Try to find instructions - look for ordered lists or divs with step-related classes
    instructions = []
    instruction_selectors = [
        ".instructions", ".recipe-instructions", ".directions", ".steps",
        ".wprm-recipe-instructions", ".method", "[class*='instruction']",
        "ol.instructions", "ol.steps", "ol.directions"
    ]
    
    for selector in instruction_selectors:
        container = soup.select_one(selector)
        if container:
            # Look for list items (ordered or unordered)
            items = container.find_all("li")
            if items:
                instructions = [item.get_text(" ", strip=True) for item in items]
                break
            # Or look for numbered divs/paragraphs
            if not items:
                items = container.find_all(["div", "p", "span"])
                instructions = [item.get_text(" ", strip=True) for item in items if item.get_text(strip=True)]
                if instructions:
                    break
    
    # Fallback: look for any ordered list that might be instructions
    if not instructions:
        # Find the largest ordered list that's likely instructions
        all_ols = soup.find_all("ol")
        if all_ols:
            # Pick the one with the most items (likely instructions)
            largest_ol = max(all_ols, key=lambda ol: len(ol.find_all("li")))
            items = largest_ol.find_all("li")
            if items and len(items) >= 3:  # At least 3 steps seems reasonable
                instructions = [item.get_text(" ", strip=True) for item in items]
    
    if instructions:
        data["recipeInstructions"] = instructions
    
    # Try to find image - look for img tags with recipe-related classes or the first large image
    image_url = None
    image_selectors = [
        ".recipe-image img", ".entry-image img", ".post-image img",
        ".featured-image img", "[class*='recipe'] img", "[class*='featured'] img"
    ]
    
    for selector in image_selectors:
        img_tag = soup.select_one(selector)
        if img_tag:
            image_url = img_tag.get("src") or img_tag.get("data-src") or img_tag.get("data-lazy-src")
            if image_url:
                break
    
    # Fallback: find the first reasonably sized image
    if not image_url:
        all_imgs = soup.find_all("img")
        for img in all_imgs:
            src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
            if src and not any(skip in src.lower() for skip in ["icon", "logo", "avatar", "button"]):
                # Check if it's a reasonable size (not a tiny icon)
                width = img.get("width")
                height = img.get("height")
                if width and height:
                    try:
                        if int(width) > 200 and int(height) > 200:
                            image_url = src
                            break
                    except (ValueError, TypeError):
                        pass
                else:
                    # No size info, but take it if it looks like an image URL
                    if any(ext in src.lower() for ext in [".jpg", ".jpeg", ".png", ".webp"]):
                        image_url = src
                        break
    
    if image_url:
        # Convert relative URLs to absolute
        if image_url.startswith("//"):
            image_url = "https:" + image_url
        elif image_url.startswith("/") and base_url:
            # Convert relative URL to absolute using base URL
            image_url = urljoin(base_url, image_url)
        elif not image_url.startswith("http") and base_url:
            # Relative URL without leading slash
            image_url = urljoin(base_url, image_url)
        data["image"] = image_url
    
    # Try to find category - look for breadcrumbs, tags, or category links
    category = None
    category_selectors = [
        ".recipe-category", ".category", ".breadcrumb a",
        ".post-category", "[class*='category'] a", ".tags a"
    ]
    
    for selector in category_selectors:
        tag = soup.select_one(selector)
        if tag:
            category = tag.get_text(strip=True)
            if category:
                break
    
    if category:
        data["recipeCategory"] = category
    
    # Only return data if we found at least title, ingredients, or instructions
    if data.get("name") or data.get("recipeIngredient") or data.get("recipeInstructions"):
        return data
    
    return None


def _build_imported_recipe(data: Dict[str, Any], soup: BeautifulSoup) -> ImportedRecipe:
    """Convert schema data into ImportedRecipe."""
    title = _string_or_default(data.get("name")) or soup.title.string.strip() if soup.title else ""

    category = _coerce_first(data.get("recipeCategory"))
    if isinstance(category, list):
        category = category[0] if category else ""

    ingredients_list = _coerce_list(data.get("recipeIngredient"))
    ingredients = "\n".join(i.strip() for i in ingredients_list if i and i.strip())

    instructions = _flatten_instructions(data.get("recipeInstructions"))

    nutrition_text = _extract_nutrition(data.get("nutrition"))

    image_value = data.get("image")
    if isinstance(image_value, list):
        image_url = next((item for item in image_value if isinstance(item, str)), "")
    elif isinstance(image_value, dict):
        image_url = _string_or_default(image_value.get("url"))
    else:
        image_url = _string_or_default(image_value)

    return ImportedRecipe(
        title=title,
        category=category or "",
        ingredients=ingredients,
        instructions=instructions,
        nutrition=nutrition_text,
        image_url=image_url or "",
    )


def _flatten_instructions(value: Any) -> str:
    """Normalise recipeInstructions to a newline separated string."""
    if not value:
        return ""

    def extract_text(item: Any) -> List[str]:
        if isinstance(item, str):
            return [item.strip()]
        if isinstance(item, dict):
            text_parts: List[str] = []
            if "text" in item and isinstance(item["text"], str):
                text_parts.append(item["text"].strip())
            if "itemListElement" in item:
                for sub in item["itemListElement"]:
                    text_parts.extend(extract_text(sub))
            return text_parts
        if isinstance(item, list):
            texts: List[str] = []
            for sub_item in item:
                texts.extend(extract_text(sub_item))
            return texts
        return []

    flattened = extract_text(value)
    return "\n".join(filter(None, (line.strip() for line in flattened)))


def _extract_nutrition(value: Any) -> str:
    """Convert nutrition data into a readable format."""
    if not value:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        fields = []
        for key, val in value.items():
            if not val:
                continue
            if isinstance(val, (int, float)):
                val_str = str(val)
            elif isinstance(val, str):
                val_str = val.strip()
            else:
                continue
            formatted_key = key.replace("Content", "").replace("_", " ").title()
            fields.append(f"{formatted_key}: {val_str}")
        return "\n".join(fields)
    return ""


def _string_or_default(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _coerce_list(value: Any) -> List[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [str(item) for item in value if item]
    return [str(value)]


def _coerce_first(value: Any) -> Any:
    if isinstance(value, list):
        return value[0] if value else ""
    return value


__all__ = ["fetch_recipe_from_url", "ImportedRecipe", "RecipeImportError"]

