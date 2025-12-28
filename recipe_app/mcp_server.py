"""
MCP (Model Context Protocol) Server for Recipe Database.
Exposes recipe database as MCP resources and tools that can be used by MCP-compatible clients.
"""

from __future__ import annotations

import json
import sys
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

# MCP SDK
try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import (
        Resource,
        Tool,
        TextContent,
        ImageContent,
        EmbeddedResource,
    )
    HAS_MCP = True
except ImportError:
    HAS_MCP = False


class RecipeMCPServer:
    """MCP Server that exposes recipe database as resources and tools."""
    
    def __init__(self, database) -> None:
        """
        Initialize the MCP server.
        
        Args:
            database: RecipeDB instance
        """
        self.database = database
        self.server = Server("recipe-database")
        self._register_handlers()
    
    def _register_handlers(self) -> None:
        """Register MCP handlers for resources and tools."""
        
        @self.server.list_resources()
        async def list_resources() -> List[Resource]:
            """List all recipes as MCP resources."""
            recipes = self.database.list_recipes()
            resources = []
            
            for recipe in recipes:
                resources.append(
                    Resource(
                        uri=f"recipe://{recipe['id']}",
                        name=recipe['title'],
                        description=f"{recipe['category']} recipe: {recipe['title']}",
                        mimeType="application/json",
                    )
                )
            
            return resources
        
        @self.server.read_resource()
        async def read_resource(uri: str) -> str:
            """Read a recipe resource by URI."""
            if not uri.startswith("recipe://"):
                raise ValueError(f"Invalid recipe URI: {uri}")
            
            recipe_id = int(uri.replace("recipe://", ""))
            recipe = self.database.get_recipe(recipe_id)
            
            if not recipe:
                raise ValueError(f"Recipe not found: {recipe_id}")
            
            return json.dumps(recipe, indent=2)
        
        @self.server.list_tools()
        async def list_tools() -> List[Tool]:
            """List available MCP tools."""
            return [
                Tool(
                    name="search_recipes",
                    description="Search recipes using semantic search. Finds recipes based on ingredients, dish types, or descriptions.",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Natural language search query (e.g., 'chicken recipes', 'vegetarian pasta', 'quick breakfast')"
                            },
                            "category": {
                                "type": "string",
                                "enum": ["Breakfast", "Lunch", "Snacks", "Dinner"],
                                "description": "Optional category filter"
                            },
                            "limit": {
                                "type": "integer",
                                "description": "Maximum number of results (default: 10)",
                                "default": 10
                            }
                        },
                        "required": ["query"]
                    }
                ),
                Tool(
                    name="get_recipe",
                    description="Get full details of a specific recipe by ID or title.",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "recipe_id": {
                                "type": "integer",
                                "description": "Recipe ID"
                            },
                            "title": {
                                "type": "string",
                                "description": "Recipe title (alternative to recipe_id)"
                            }
                        }
                    }
                ),
                Tool(
                    name="list_recipes_by_category",
                    description="List all recipes in a specific category.",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "category": {
                                "type": "string",
                                "enum": ["Breakfast", "Lunch", "Snacks", "Dinner"],
                                "description": "Recipe category"
                            }
                        },
                        "required": ["category"]
                    }
                ),
                Tool(
                    name="create_meal_plan",
                    description="Create a meal plan based on requirements. Uses semantic search to find suitable recipes. Can include specific recipes (e.g., 'include 1 burger and 1 lentil recipe').",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "days": {
                                "type": "integer",
                                "description": "Number of days for the meal plan",
                                "default": 7
                            },
                            "dietary_restrictions": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Dietary restrictions (e.g., ['vegetarian', 'gluten-free'])"
                            },
                            "preferences": {
                                "type": "string",
                                "description": "Preferences or specific recipe requirements (e.g., 'quick meals', 'include 1 burger and 1 lentil recipe', 'healthy')"
                            },
                            "required_recipes": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "query": {"type": "string", "description": "Recipe search query (e.g., 'burger', 'lentil')"},
                                        "count": {"type": "integer", "description": "Number of times to include this recipe", "default": 1}
                                    },
                                    "required": ["query"]
                                },
                                "description": "Specific recipes that must be included in the meal plan"
                            }
                        },
                        "required": []
                    }
                ),
            ]
        
        @self.server.call_tool()
        async def call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
            """Execute an MCP tool call."""
            if name == "search_recipes":
                query = arguments.get("query", "")
                category = arguments.get("category")
                limit = arguments.get("limit", 10)
                
                results = self.database.search_recipes_semantic(
                    query=query,
                    threshold=0.3,
                    top_k=limit,
                    category_filter=category,
                )
                
                if not results:
                    return [TextContent(
                        type="text",
                        text="No recipes found matching the search criteria."
                    )]
                
                result_text = f"Found {len(results)} recipe(s):\n\n"
                for recipe in results:
                    score = recipe.get("_similarity_score", 0.0)
                    result_text += f"- {recipe['title']} (ID: {recipe['id']}, Category: {recipe['category']}, Relevance: {score:.1%})\n"
                    result_text += f"  Ingredients: {recipe['ingredients'][:100]}...\n\n"
                
                return [TextContent(type="text", text=result_text)]
            
            elif name == "get_recipe":
                recipe_id = arguments.get("recipe_id")
                title = arguments.get("title")
                
                if recipe_id:
                    recipe = self.database.get_recipe(recipe_id)
                elif title:
                    all_recipes = self.database.list_recipes()
                    recipe = next((r for r in all_recipes if r["title"].lower() == title.lower()), None)
                else:
                    return [TextContent(type="text", text="Error: Please provide either recipe_id or title.")]
                
                if not recipe:
                    return [TextContent(type="text", text=f"Recipe not found (ID: {recipe_id or 'N/A'}, Title: {title or 'N/A'}).")]
                
                details = f"""Recipe: {recipe['title']}
Category: {recipe['category']}
ID: {recipe['id']}

Ingredients:
{recipe['ingredients']}

Instructions:
{recipe['instructions']}
"""
                return [TextContent(type="text", text=details)]
            
            elif name == "list_recipes_by_category":
                category = arguments.get("category")
                recipes = self.database.list_recipes(category=category)
                
                if not recipes:
                    return [TextContent(type="text", text=f"No recipes found in category: {category}")]
                
                result_text = f"Recipes in {category} category ({len(recipes)} total):\n\n"
                for recipe in recipes:
                    result_text += f"- {recipe['title']} (ID: {recipe['id']})\n"
                
                return [TextContent(type="text", text=result_text)]
            
            elif name == "create_meal_plan":
                days = arguments.get("days", 7)
                dietary_restrictions = arguments.get("dietary_restrictions", [])
                preferences = arguments.get("preferences", "")
                required_recipes = arguments.get("required_recipes", [])  # New parameter
                
                # Parse required recipes from preferences if not explicitly provided
                if not required_recipes and preferences:
                    required_recipes = self._parse_required_recipes(preferences)
                
                # Find required recipes using semantic search
                required_recipe_results = {}
                for recipe_req in required_recipes:
                    query = recipe_req.get("query", "")
                    count = recipe_req.get("count", 1)
                    
                    # Search for the recipe
                    results = self.database.search_recipes_semantic(
                        query=query,
                        threshold=0.3,
                        top_k=count,
                    )
                    
                    if results:
                        key = f"{query}_{count}"
                        required_recipe_results[key] = results[:count]
                
                # Build search query from requirements
                query_parts = []
                if dietary_restrictions:
                    query_parts.extend(dietary_restrictions)
                if preferences:
                    # Remove required recipe mentions from preferences to avoid duplication
                    clean_prefs = self._clean_preferences(preferences, required_recipes)
                    if clean_prefs:
                        query_parts.append(clean_prefs)
                
                # Get recipes for each meal type
                meal_plan = []
                categories = ["Breakfast", "Lunch", "Dinner", "Snacks"]
                used_recipe_ids = set()  # Track used recipes to avoid duplicates
                required_recipe_queue = self._create_required_recipe_queue(required_recipe_results)
                
                for day in range(1, days + 1):
                    day_plan = {"day": day, "meals": {}}
                    
                    for category in categories:
                        # First, try to use a required recipe if available for this category
                        recipe = None
                        if required_recipe_queue:
                            # Check if we can use a required recipe for this meal
                            for req_key, req_recipes in list(required_recipe_queue.items()):
                                if req_recipes:
                                    candidate = req_recipes[0]
                                    # Use if category matches or if no category preference
                                    if not candidate.get("category") or candidate["category"] == category:
                                        recipe = req_recipes.pop(0)
                                        used_recipe_ids.add(recipe["id"])
                                        if not req_recipes:
                                            del required_recipe_queue[req_key]
                                        break
                        
                        # If no required recipe used, search normally
                        if not recipe:
                            search_query = " ".join(query_parts) if query_parts else category.lower()
                            results = self.database.search_recipes_semantic(
                                query=f"{search_query} {category.lower()}",
                                threshold=0.3,
                                top_k=5,  # Get more options to avoid duplicates
                                category_filter=category,
                            )
                            
                            # Filter out already used recipes
                            available_results = [r for r in results if r["id"] not in used_recipe_ids]
                            
                            if available_results:
                                recipe = available_results[0]
                                used_recipe_ids.add(recipe["id"])
                            else:
                                # Fallback to any recipe in category
                                all_in_category = self.database.list_recipes(category=category)
                                available_fallback = [r for r in all_in_category if r["id"] not in used_recipe_ids]
                                if available_fallback:
                                    recipe = available_fallback[0]
                                    used_recipe_ids.add(recipe["id"])
                        
                        if recipe:
                            day_plan["meals"][category] = {
                                "title": recipe["title"],
                                "id": recipe["id"],
                                "category": recipe.get("category", category)
                            }
                        else:
                            day_plan["meals"][category] = None
                    
                    meal_plan.append(day_plan)
                
                # Format meal plan as calendar view
                plan_text = self._format_calendar_view(meal_plan, days)
                
                return [TextContent(type="text", text=plan_text)]
            
            else:
                return [TextContent(type="text", text=f"Unknown tool: {name}")]
    
    def _parse_required_recipes(self, preferences: str) -> List[Dict[str, Any]]:
        """Parse required recipes from preferences text.
        
        Examples:
        - "include 1 burger and 1 lentil recipe" -> [{"query": "burger", "count": 1}, {"query": "lentil", "count": 1}]
        - "2 chicken recipes" -> [{"query": "chicken", "count": 2}]
        """
        required = []
        text = preferences.lower()
        
        # Pattern to match "N recipe_type" or "recipe_type recipe"
        patterns = [
            (r'(\d+)\s+(\w+)\s+recipe', lambda m: {"query": m.group(2), "count": int(m.group(1))}),
            (r'(\d+)\s+(\w+)', lambda m: {"query": m.group(2), "count": int(m.group(1))}),
            (r'1\s+(\w+)\s+recipe', lambda m: {"query": m.group(1), "count": 1}),
            (r'(\w+)\s+recipe', lambda m: {"query": m.group(1), "count": 1}),
        ]
        
        # Look for "include" keyword
        if "include" in text:
            # Extract the part after "include"
            include_part = re.search(r'include\s+(.+?)(?:\.|$|and\s+meal)', text, re.IGNORECASE)
            if include_part:
                text = include_part.group(1)
        
        # Try to find recipe requirements
        for pattern, extractor in patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                try:
                    req = extractor(match)
                    if req["query"] not in ["recipe", "recipes", "meal", "meals", "plan"]:
                        required.append(req)
                except:
                    continue
        
        # Also look for common recipe keywords
        recipe_keywords = ["burger", "lentil", "pasta", "chicken", "beef", "pasta", "salad", "soup", "pizza"]
        for keyword in recipe_keywords:
            if keyword in text:
                # Count occurrences
                count = len(re.findall(rf'\b{keyword}\b', text))
                if count > 0:
                    # Check if already added
                    if not any(r["query"] == keyword for r in required):
                        required.append({"query": keyword, "count": count})
        
        return required
    
    def _clean_preferences(self, preferences: str, required_recipes: List[Dict[str, Any]]) -> str:
        """Remove required recipe mentions from preferences text."""
        if not required_recipes:
            return preferences
        
        cleaned = preferences
        for req in required_recipes:
            query = req.get("query", "")
            if query:
                # Remove mentions of this recipe
                pattern = rf'\b{re.escape(query)}\b'
                cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE)
        
        # Clean up extra spaces
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        return cleaned
    
    def _create_required_recipe_queue(self, required_recipe_results: Dict) -> Dict[str, List]:
        """Create a queue of required recipes to be distributed across the meal plan."""
        queue = {}
        for key, recipes in required_recipe_results.items():
            queue[key] = recipes.copy()
        return queue
    
    def _format_calendar_view(self, meal_plan: List[Dict], days: int) -> str:
        """Format meal plan as a calendar-style view."""
        categories = ["Breakfast", "Lunch", "Dinner", "Snacks"]
        
        # Build calendar header
        lines = []
        lines.append("=" * 80)
        lines.append(f"MEAL PLAN CALENDAR - {days} Day(s)")
        lines.append("=" * 80)
        lines.append("")
        
        # Header row
        header = f"{'Meal':<15}"
        for day in range(1, days + 1):
            header += f"Day {day:<12}"
        lines.append(header)
        lines.append("-" * 80)
        
        # Meal rows
        for category in categories:
            row = f"{category:<15}"
            for day_plan in meal_plan:
                meal = day_plan["meals"].get(category)
                if meal:
                    if isinstance(meal, dict):
                        title = meal["title"]
                        # Truncate long titles
                        if len(title) > 12:
                            title = title[:9] + "..."
                        row += f"{title:<12}"
                    else:
                        row += f"{meal:<12}"
                else:
                    row += f"{'---':<12}"
            lines.append(row)
        
        lines.append("")
        lines.append("=" * 80)
        lines.append("DETAILED MEAL PLAN:")
        lines.append("=" * 80)
        lines.append("")
        
        # Detailed view
        for day_plan in meal_plan:
            lines.append(f"Day {day_plan['day']}:")
            for category in categories:
                meal = day_plan["meals"].get(category)
                if meal:
                    if isinstance(meal, dict):
                        lines.append(f"  {category}: {meal['title']} (ID: {meal['id']})")
                    else:
                        lines.append(f"  {category}: {meal}")
                else:
                    lines.append(f"  {category}: No recipe assigned")
            lines.append("")
        
        return "\n".join(lines)


async def run_server():
    """Main entry point for MCP server."""
    from db import get_database
    
    database = get_database()
    server = RecipeMCPServer(database)
    
    import asyncio
    asyncio.run(server.run())


if __name__ == "__main__":
    main()

