"""
Local LLM Assistant using Ollama (100% FREE, no API keys needed).
Alternative to OpenAI/Anthropic that runs completely locally.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional
import re
import random

# Try to import requests for Ollama API
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False
    requests = None  # type: ignore


class LocalLLMAssistant:
    """Local LLM assistant using Ollama (free, no API keys)."""
    
    def __init__(self, database, model: str = "llama3.2:3b", base_url: str = "http://localhost:11434") -> None:
        """
        Initialize local LLM assistant.
        
        Args:
            database: RecipeDB instance
            model: Ollama model name (default: llama3.2:3b - small and fast)
            base_url: Ollama API base URL
        """
        self.database = database
        self.model = model
        self.base_url = base_url
        self.conversation_history: List[Dict[str, str]] = []
        self.last_meal_plan = None  # Store last meal plan created
        self._check_ollama()
    
    def _check_ollama(self) -> None:
        """Check if Ollama is running and model is available."""
        if not HAS_REQUESTS:
            raise ImportError("requests library required. Install with: pip install requests")
        
        try:
            # Check if Ollama is running
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if response.status_code != 200:
                raise ConnectionError("Ollama is not running. Start it with: ollama serve")
            
            # Check if model is available
            models = response.json().get("models", [])
            model_names = [m.get("name", "") for m in models]
            
            if self.model not in model_names:
                raise ValueError(
                    f"Model '{self.model}' not found. Available models: {', '.join(model_names)}\n"
                    f"Install with: ollama pull {self.model}"
                )
        except requests.exceptions.ConnectionError:
            raise ConnectionError(
                "Cannot connect to Ollama. Make sure Ollama is running:\n"
                "1. Install Ollama from https://ollama.com\n"
                "2. Start it: ollama serve\n"
                "3. Pull a model: ollama pull llama3.2:3b"
            )
    
    def _call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> str:
        """Execute a tool call (same as recipe_assistant.py)."""
        try:
            if tool_name == "search_recipes":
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
                    return "No recipes found matching the search criteria."
                
                result_text = f"Found {len(results)} recipe(s):\n\n"
                for recipe in results:
                    score = recipe.get("_similarity_score", 0.0)
                    result_text += f"- {recipe['title']} (ID: {recipe['id']}, Category: {recipe['category']}, Relevance: {score:.1%})\n"
                
                return result_text
            
            elif tool_name == "get_recipe_details":
                recipe_id = arguments.get("recipe_id")
                title = arguments.get("title")
                
                if recipe_id:
                    recipe = self.database.get_recipe(recipe_id)
                elif title:
                    all_recipes = self.database.list_recipes()
                    recipe = next((r for r in all_recipes if r["title"].lower() == title.lower()), None)
                else:
                    return "Error: Please provide either recipe_id or title."
                
                if not recipe:
                    return f"Recipe not found."
                
                details = f"""Recipe: {recipe['title']}
Category: {recipe['category']}
ID: {recipe['id']}

Ingredients:
{recipe['ingredients']}

Instructions:
{recipe['instructions']}
"""
                return details
            
            elif tool_name == "list_recipes_by_category":
                category = arguments.get("category")
                recipes = self.database.list_recipes(category=category)
                
                if not recipes:
                    return f"No recipes found in category: {category}"
                
                result_text = f"Recipes in {category} category ({len(recipes)} total):\n\n"
                for recipe in recipes:
                    result_text += f"- {recipe['title']} (ID: {recipe['id']})\n"
                
                return result_text
            
            elif tool_name == "list_all_recipes":
                limit = arguments.get("limit", 50)
                recipes = self.database.list_recipes()
                recipes = recipes[:limit]
                
                if not recipes:
                    return "No recipes found in database."
                
                result_text = f"All recipes ({len(recipes)} shown):\n\n"
                for recipe in recipes:
                    result_text += f"- {recipe['title']} (ID: {recipe['id']}, Category: {recipe['category']})\n"
                
                return result_text
            
            elif tool_name == "create_meal_plan":
                days = int(arguments.get("days", 3) or 3)
                include_breakfast = bool(arguments.get("include_breakfast", True))
                include_lunch = bool(arguments.get("include_lunch", True))
                include_dinner = bool(arguments.get("include_dinner", True))
                prefs = arguments.get("dietary_preferences", "")

                # Fetch and bucket recipes by category
                all_recipes = self.database.list_recipes()
                by_cat: Dict[str, List[Dict[str, Any]]] = {"Breakfast": [], "Lunch": [], "Dinner": [], "Snacks": []}
                for r in all_recipes:
                    cat = r.get("category")
                    if cat in by_cat:
                        by_cat[cat].append(r)

                import random
                for cat in by_cat:
                    random.shuffle(by_cat[cat])

                def take_next(category: str) -> Optional[Dict[str, Any]]:
                    items = by_cat.get(category, [])
                    if not items:
                        return None
                    return items.pop(0)

                plan = []
                for day in range(1, days + 1):
                    day_plan = {"day": day, "meals": {}}
                    if include_breakfast:
                        meal = take_next("Breakfast")
                        if meal:
                            day_plan["meals"]["Breakfast"] = {
                                "title": meal["title"],
                                "id": meal["id"],
                                "category": meal.get("category", "Breakfast")
                            }
                    if include_lunch:
                        meal = take_next("Lunch")
                        if meal:
                            day_plan["meals"]["Lunch"] = {
                                "title": meal["title"],
                                "id": meal["id"],
                                "category": meal.get("category", "Lunch")
                            }
                    if include_dinner:
                        meal = take_next("Dinner")
                        if meal:
                            day_plan["meals"]["Dinner"] = {
                                "title": meal["title"],
                                "id": meal["id"],
                                "category": meal.get("category", "Dinner")
                            }
                    plan.append(day_plan)

                # Store meal plan for UI access
                self.last_meal_plan = plan

                # Format plan
                plan_text = f"Meal Plan for {days} day(s)\n"
                if prefs:
                    plan_text += f"Preferences: {prefs}\n"
                plan_text += "\n"
                for day_plan in plan:
                    plan_text += f"Day {day_plan['day']}:\n"
                    for meal_type, meal_data in day_plan["meals"].items():
                        if isinstance(meal_data, dict):
                            plan_text += f"  {meal_type}: {meal_data['title']}\n"
                        else:
                            plan_text += f"  {meal_type}: {meal_data}\n"
                    plan_text += "\n"

                return plan_text
            
            else:
                return f"Unknown tool: {tool_name}"
        
        except Exception as e:
            return f"Error executing tool {tool_name}: {str(e)}"
    
    def chat(self, user_message: str) -> str:
        """
        Process a user message using local LLM.
        """
        # Deterministic path for meal-plan intent: use only DB recipes, no LLM
        params = self._extract_meal_plan_params(user_message)
        if params:
            return self._call_tool("create_meal_plan", params)

        # Add user message to history
        self.conversation_history.append({"role": "user", "content": user_message})
        
        # Build system prompt with tool descriptions
        system_prompt = """You are a helpful recipe assistant. You can help users:
- Find recipes using semantic search
- Create meal plans
- Answer questions about recipes
- Provide cooking advice

STRICT RULES:
- Only use recipes returned by tools; NEVER invent new recipes.
- If no recipe exists for a meal, say so explicitly.
- Use tools before answering; prefer create_meal_plan for meal plans.

You have access to these tools:
1. search_recipes(query, category, limit) - Search recipes (database only)
2. get_recipe_details(recipe_id or title) - Get recipe details
3. list_recipes_by_category(category) - List recipes by category
4. list_all_recipes(limit) - List all recipes
5. create_meal_plan(days, include_breakfast, include_lunch, include_dinner, dietary_preferences) - Build plans from DB recipes only

When the user asks a question, think about what tool you need, then use it.
Format tool calls as: TOOL: tool_name(arg1=value1, arg2=value2)

After getting tool results, provide a helpful response to the user."""
        
        # Prepare messages for Ollama
        messages = [
            {"role": "system", "content": system_prompt},
        ] + self.conversation_history[-10:]  # Keep last 10 messages for context
        
        try:
            # Call Ollama API
            response = requests.post(
                f"{self.base_url}/api/chat",
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                },
                timeout=60,
            )
            
            if response.status_code != 200:
                raise Exception(f"Ollama API error: {response.status_code} - {response.text}")
            
            result = response.json()
            assistant_message = result.get("message", {}).get("content", "I apologize, but I couldn't generate a response.")
            
            # Check if response contains tool calls (simple parsing)
            if "TOOL:" in assistant_message:
                # Extract and execute tool calls
                lines = assistant_message.split("\n")
                tool_results = []
                final_response = []
                
                for line in lines:
                    if line.strip().startswith("TOOL:"):
                        # Parse tool call
                        tool_part = line.replace("TOOL:", "").strip()
                        try:
                            # Simple parsing (can be improved)
                            if "search_recipes" in tool_part:
                                # Extract query
                                import re
                                query_match = re.search(r'query=["\']([^"\']+)["\']', tool_part)
                                category_match = re.search(r'category=["\']([^"\']+)["\']', tool_part)
                                
                                query = query_match.group(1) if query_match else user_message
                                category = category_match.group(1) if category_match else None
                                
                                tool_result = self._call_tool("search_recipes", {
                                    "query": query,
                                    "category": category,
                                    "limit": 10
                                })
                                tool_results.append(tool_result)
                                final_response.append(f"[Searching recipes...]\n{tool_result}")
                            else:
                                final_response.append(line)
                        except Exception as e:
                            final_response.append(f"[Tool execution error: {str(e)}]")
                    else:
                        final_response.append(line)
                
                if tool_results:
                    # Get final response with tool results
                    context_messages = messages + [
                        {"role": "assistant", "content": assistant_message},
                        {"role": "user", "content": f"Tool results: {json.dumps(tool_results)}"}
                    ]
                    
                    final_response_obj = requests.post(
                        f"{self.base_url}/api/chat",
                        json={
                            "model": self.model,
                            "messages": context_messages,
                            "stream": False,
                        },
                        timeout=60,
                    )
                    
                    if final_response_obj.status_code == 200:
                        final_result = final_response_obj.json()
                        assistant_message = final_result.get("message", {}).get("content", "\n".join(final_response))
                else:
                    assistant_message = "\n".join(final_response)
            
            # Add assistant response to history
            self.conversation_history.append({"role": "assistant", "content": assistant_message})
            
            return assistant_message
        
        except Exception as e:
            error_msg = f"I encountered an error: {str(e)}"
            self.conversation_history.append({"role": "assistant", "content": error_msg})
            return error_msg
    
    def clear_history(self) -> None:
        """Clear conversation history."""
        self.conversation_history = []

    @staticmethod
    def _is_meal_plan_request(text: str) -> bool:
        t = text.lower()
        return any(
            phrase in t
            for phrase in [
                "meal plan",
                "plan my meals",
                "plan meals",
                "weekly plan",
                "week plan",
                "plan for a week",
            ]
        )

    @staticmethod
    def _extract_meal_plan_params(text: str) -> Optional[Dict[str, Any]]:
        if not LocalLLMAssistant._is_meal_plan_request(text):
            return None

        t = text.lower()

        # days - Fix regex pattern (remove double backslashes)
        days = 3  # Default
        # Try multiple patterns to catch "1 day", "for 1 day", "1 day only", etc.
        patterns = [
            r'(\d+)\s+day\s+only',  # "1 day only"
            r'for\s+(\d+)\s+day',    # "for 1 day"
            r'(\d+)\s+day',          # "1 day" or "1 day plan"
            r'(\d+)\s+days',         # "1 days" (plural)
        ]
        
        for pattern in patterns:
            m = re.search(pattern, t)
            if m:
                try:
                    days = max(1, min(31, int(m.group(1))))
                    break  # Use first match
                except (ValueError, IndexError):
                    continue

        # meal inclusions
        include_breakfast = "breakfast" in t
        include_lunch = "lunch" in t
        include_dinner = "dinner" in t

        # If none specified, include all
        if not (include_breakfast or include_lunch or include_dinner):
            include_breakfast = include_lunch = include_dinner = True

        return {
            "days": days,
            "include_breakfast": include_breakfast,
            "include_lunch": include_lunch,
            "include_dinner": include_dinner,
            "dietary_preferences": "",
        }


def get_local_assistant(database, model: str = "llama3.2:3b") -> LocalLLMAssistant:
    """Get or create a local LLM assistant."""
    return LocalLLMAssistant(database, model=model)

