"""
Utilities for extracting recipe data from images using OCR.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import List

from PIL import Image, ImageFilter, ImageOps

from importer import ImportedRecipe

try:
    import pytesseract
    from pytesseract import TesseractError, TesseractNotFoundError

    HAS_PYTESSERACT = True
except ImportError:  # pragma: no cover - optional dependency
    pytesseract = None  # type: ignore
    TesseractError = Exception  # type: ignore
    TesseractNotFoundError = Exception  # type: ignore
    HAS_PYTESSERACT = False


class OCRImportError(Exception):
    """Raised when an OCR operation fails."""


def extract_recipe_from_image(image_path: Path) -> ImportedRecipe:
    """Perform OCR on the provided image and parse the text into recipe fields."""
    if not HAS_PYTESSERACT:
        raise OCRImportError(
            "pytesseract is not installed. Install it with 'pip install pytesseract'."
        )

    if not image_path.exists():
        raise OCRImportError(f"Image file not found: {image_path}")

    try:
        image = Image.open(image_path)
    except Exception as exc:
        raise OCRImportError(f"Unable to open image: {exc}") from exc

    processed = _preprocess_image(image)

    try:
        raw_text = pytesseract.image_to_string(processed, lang="eng")
    except TesseractNotFoundError as exc:
        raise OCRImportError(
            "Tesseract OCR engine is not installed on this system. "
            "Install Tesseract (https://github.com/tesseract-ocr/tesseract) and try again."
        ) from exc
    except TesseractError as exc:
        raise OCRImportError(f"OCR failed: {exc}") from exc

    if not raw_text or not raw_text.strip():
        raise OCRImportError("No text could be extracted from the image.")

    return _parse_recipe_text(raw_text, image_path)


def _preprocess_image(image: Image.Image) -> Image.Image:
    """Apply basic preprocessing to improve OCR accuracy."""
    gray = image.convert("L")
    gray = ImageOps.autocontrast(gray)
    gray = gray.filter(ImageFilter.MedianFilter())
    return gray


def _parse_recipe_text(text: str, image_path: Path) -> ImportedRecipe:
    """Convert OCR text into an ImportedRecipe structure."""
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line]

    if not lines:
        raise OCRImportError("OCR produced empty output.")

    title = lines[0]

    ingredient_headers = {"ingredient", "ingredients"}
    instruction_headers = {
        "instruction",
        "instructions",
        "direction",
        "directions",
        "method",
        "preparation",
        "steps",
    }

    ingredients: List[str] = []
    instructions: List[str] = []

    current_section = None

    for line in lines[1:]:
        normalized = _normalize_header(line)
        if normalized in ingredient_headers:
            current_section = "ingredients"
            continue
        if normalized in instruction_headers:
            current_section = "instructions"
            continue

        if current_section == "ingredients":
            ingredients.append(line)
        elif current_section == "instructions":
            instructions.append(line)

    # If no headers detected, attempt heuristics
    if not ingredients:
        ingredients = _extract_bulleted_lines(lines[1:])

    if not instructions:
        instructions = _extract_numbered_lines(lines[1:])

    if not instructions:
        # Fallback: use all remaining text
        instructions = lines[1:]

    ingredients_text = "\n".join(_clean_line(line) for line in ingredients if line)
    instructions_text = "\n".join(_clean_line(line) for line in instructions if line)

    notes: List[str] = []
    notes.append(f"Source Image: {image_path}")

    instructions_combined = instructions_text
    if notes:
        notes_block = "\n\n".join(notes)
        instructions_combined = (
            f"{instructions_text}\n\n{notes_block}".strip()
            if instructions_text
            else notes_block
        )

    return ImportedRecipe(
        title=title,
        category="",
        ingredients=ingredients_text,
        instructions=instructions_combined,
        nutrition="",
        image_url=str(image_path),
    )


def _normalize_header(line: str) -> str:
    return re.sub(r"[^a-z]", "", line.lower())


def _clean_line(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip(" -•\t")


def _extract_bulleted_lines(lines: List[str]) -> List[str]:
    """Return lines that appear to be bulleted or short ingredient entries."""
    bullets = []
    for line in lines:
        if re.match(r"^[-*•\u2022]\s*", line) or len(line) <= 60:
            bullets.append(line)
    return bullets


def _extract_numbered_lines(lines: List[str]) -> List[str]:
    """Return lines that appear to be numbered steps."""
    numbered = []
    for line in lines:
        if re.match(r"^\d+[\).\s]", line):
            numbered.append(line)
    return numbered


__all__ = ["extract_recipe_from_image", "OCRImportError"]

