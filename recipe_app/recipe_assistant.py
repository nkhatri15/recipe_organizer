"""
AI Recipe Assistant with LLM integration.
Provides conversational assistance for meal planning, recipe recommendations, and cooking advice.
Uses tools/functions (similar to MCP) to interact with the recipe database.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
import re
import random

# Try to import OpenAI (primary option)
try:
    import openai
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False
    openai = None  # type: ignore

# Try to import Anthropic (alternative option)
try:
    import anthropic
    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False
    anthropic = None  # type: ignore


@dataclass
class Message:
    """Represents a chat message."""
    role: str  # "user", "assistant", "system"
    content: str
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_results: Optional[str] = None


class RecipeAssistant:
    """AI assistant for recipe management and meal planning."""
    
    def __init__(
        self,
        database,
        provider: str = "openai",
        model: Optional[str] = None,
        api_key: Optional[str] = None,
    ) -> None:
        """
        Initialize the recipe assistant.
        
        Args:
            database: RecipeDB instance
            provider: LLM provider ("openai", "anthropic", or "local")
            model: Model name (auto-selected if None)
            api_key: API key for the provider (or use environment variable)
        """
        self.database = database
        self.provider = provider.lower()
        self.conversation_history: List[Message] = []
        self.last_meal_plan = None  # Store last meal plan created
        
        # Set up LLM client
        if self.provider == "openai":
            self._setup_openai(model, api_key)
        elif self.provider == "anthropic":
            self._setup_anthropic(model, api_key)
        else:
            raise ValueError(f"Unsupported provider: {provider}")
        
        # Initialize with system prompt
        self._initialize_system()
    
    def _setup_openai(self, model: Optional[str], api_key: Optional[str]) -> None:
        """Set up OpenAI client."""
        if not HAS_OPENAI:
            raise ImportError(
                "OpenAI not installed. Install with: pip install openai\n"
                "Or use Anthropic: pip install anthropic"
            )
        
        if api_key:
            openai.api_key = api_key
        elif not openai.api_key:
            # Try to get from environment
            import os
            openai.api_key = os.getenv("OPENAI_API_KEY")
        
        if not openai.api_key:
            raise ValueError(
                "OpenAI API key not found. Set OPENAI_API_KEY environment variable "
                "or pass api_key parameter."
            )
        
        self.model = model or "gpt-4o-mini"  # Cost-effective model
        self.client = openai.OpenAI(api_key=openai.api_key)
        self.use_openai = True
    
    def _setup_anthropic(self, model: Optional[str], api_key: Optional[str]) -> None:
        """Set up Anthropic client."""
        if not HAS_ANTHROPIC:
            raise ImportError(
                "Anthropic not installed. Install with: pip install anthropic\n"
                "Or use OpenAI: pip install openai"
            )
        
        if api_key:
            self.api_key = api_key
        else:
            import os
            self.api_key = os.getenv("ANTHROPIC_API_KEY")
        
        if not self.api_key:
            raise ValueError(
                "Anthropic API key not found. Set ANTHROPIC_API_KEY environment variable "
                "or pass api_key parameter."
            )
        
        self.model = model or "claude-3-5-sonnet-20241022"
        self.client = anthropic.Anthropic(api_key=self.api_key)
        self.use_openai = False
    
    def _initialize_system(self) -> None:
        """Initialize with system prompt and tool definitions."""
        system_prompt = """You are a helpful recipe assistant for a recipe management application.

STRICT RULES (must follow):
- ONLY use recipes that come from the provided tools (search/list/get). NEVER invent new recipes.
- If no suitable recipe exists for a meal, clearly say so (e.g., "No recipe available for Dinner").
- When creating meal plans, use only the recipes returned by tools. Do not add external recipes.
- Prefer the `create_meal_plan` tool for meal plans; otherwise, call search/list tools first and pick only returned items.

Your role is to:
- Help users find recipes based on their preferences and requirements
- Create meal plans based on dietary restrictions, preferences, and number of meals (using only in-database recipes)
- Provide cooking advice and tips grounded in the provided recipes
- Answer questions about recipes in the user's database
- Have natural, conversational interactions

You have access to tools that let you:
- Search recipes using semantic search
- Get detailed information about specific recipes
- List recipes by category
- Access all recipes in the database
- Create meal plans strictly from available recipes

Be friendly, helpful, and conversational. Always base your responses on the actual recipes returned by tools."""
        
        self.conversation_history.append(Message(role="system", content=system_prompt))
    
    def get_tools(self) -> List[Dict[str, Any]]:
        """Define tools/functions available to the LLM."""
        return [
            {
                "type": "function",
                "function": {
                    "name": "search_recipes",
                    "description": "Search recipes using semantic search. Use this to find recipes based on ingredients, dish types, or descriptions. Returns ONLY recipes from the database.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Natural language search query (e.g., 'chicken recipes', 'vegetarian pasta', 'quick breakfast')"
                            },
                            "category": {
                                "type": "string",
                                "enum": ["Breakfast", "Lunch", "Snacks", "Dinner", None],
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
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_recipe_details",
                    "description": "Get full details of a specific recipe by ID or title.",
                    "parameters": {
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
                    },
                    "required": []
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "list_recipes_by_category",
                    "description": "List all recipes in a specific category.",
                    "parameters": {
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
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "list_all_recipes",
                    "description": "Get a list of all available recipes with basic information (database only).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "limit": {
                                "type": "integer",
                                "description": "Maximum number of recipes to return (default: 50)",
                                "default": 50
                            }
                        },
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "create_meal_plan",
                    "description": "Create a meal plan using ONLY recipes from the database.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "days": {
                                "type": "integer",
                                "description": "Number of days for the meal plan",
                                "default": 7
                            },
                            "include_breakfast": {
                                "type": "boolean",
                                "description": "Include breakfast",
                                "default": True
                            },
                            "include_lunch": {
                                "type": "boolean",
                                "description": "Include lunch",
                                "default": True
                            },
                            "include_dinner": {
                                "type": "boolean",
                                "description": "Include dinner",
                                "default": True
                            },
                            "dietary_preferences": {
                                "type": "string",
                                "description": "Preferences or restrictions (e.g., vegetarian, gluten-free, high-protein)"
                            }
                        },
                        "required": ["days"]
                    }
                }
            }
        ]
    
    def _call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> str:
        """Execute a tool call and return the result."""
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
                    # Find recipe by title
                    all_recipes = self.database.list_recipes()
                    recipe = next((r for r in all_recipes if r["title"].lower() == title.lower()), None)
                else:
                    return "Error: Please provide either recipe_id or title."
                
                if not recipe:
                    return f"Recipe not found (ID: {recipe_id or 'N/A'}, Title: {title or 'N/A'})."
                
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

                # Fetch and bucket recipes by category (no repeats; blank if not enough)
                all_recipes = self.database.list_recipes()
                by_cat: Dict[str, List[Dict[str, Any]]] = {"Breakfast": [], "Lunch": [], "Dinner": [], "Snacks": []}
                for r in all_recipes:
                    cat = r.get("category")
                    if cat in by_cat:
                        by_cat[cat].append(r)

                # Shuffle each category to avoid repeats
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
        Process a user message and return assistant response.
        """
        # Deterministic path for meal-plan intent: use only DB recipes, no LLM
        meal_plan_params = self._extract_meal_plan_params(user_message)
        if meal_plan_params:
            plan = self._call_tool("create_meal_plan", meal_plan_params)
            return plan

        # Add user message to history
        self.conversation_history.append(Message(role="user", content=user_message))
        
        # Prepare messages for LLM
        system_msg, messages = self._prepare_messages()
        
        try:
            if self.use_openai:
                response = self._chat_openai(system_msg, messages)
            else:
                response = self._chat_anthropic(system_msg, messages)
            
            # Add assistant response to history
            self.conversation_history.append(Message(role="assistant", content=response))
            
            return response
        
        except Exception as e:
            error_msg = f"I encountered an error: {str(e)}"
            self.conversation_history.append(Message(role="assistant", content=error_msg))
            return error_msg
    
    def _prepare_messages(self) -> tuple[str, List[Dict[str, Any]]]:
        """Convert conversation history to LLM message format."""
        system_msg = ""
        messages = []
        
        for msg in self.conversation_history:
            if msg.role == "system":
                system_msg = msg.content
            elif msg.role == "user":
                messages.append({"role": "user", "content": msg.content})
            elif msg.role == "assistant":
                messages.append({"role": "assistant", "content": msg.content})
        
        return system_msg, messages

    @staticmethod
    def _is_meal_plan_request(text: str) -> bool:
        """Heuristic to detect meal plan intents."""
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
        """Parse meal plan parameters from user text."""
        if not RecipeAssistant._is_meal_plan_request(text):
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
    
    def _chat_openai(self, system_msg: str, messages: List[Dict[str, Any]]) -> str:
        """Chat using OpenAI API with function calling."""
        max_iterations = 5
        iteration = 0
        
        # Prepare messages with system message
        api_messages = [{"role": "system", "content": system_msg}] + messages if system_msg else messages
        
        while iteration < max_iterations:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=api_messages,
                tools=self.get_tools(),
                tool_choice="auto",
            )
            
            message = response.choices[0].message
            
            # Add assistant message to conversation
            assistant_msg = {"role": "assistant", "content": message.content or ""}
            if message.tool_calls:
                assistant_msg["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        }
                    }
                    for tc in message.tool_calls
                ]
            api_messages.append(assistant_msg)
            
            # Check if tool calls are needed
            if message.tool_calls:
                tool_results = []
                for tool_call in message.tool_calls:
                    tool_name = tool_call.function.name
                    try:
                        arguments = json.loads(tool_call.function.arguments)
                    except json.JSONDecodeError:
                        arguments = {}
                    
                    # Execute tool
                    tool_result = self._call_tool(tool_name, arguments)
                    
                    # Add tool result to messages
                    tool_results.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": tool_result,
                    })
                
                api_messages.extend(tool_results)
                iteration += 1
                continue
            
            # No more tool calls, return final response
            return message.content or "I apologize, but I couldn't generate a response."
        
        return "I'm having trouble processing that request. Please try rephrasing."
    
    def _chat_anthropic(self, system_msg: str, messages: List[Dict[str, Any]]) -> str:
        """Chat using Anthropic API with tool use."""
        # Anthropic uses a different format
        user_messages = messages
        
        # Convert tools format for Anthropic
        tools = []
        for tool in self.get_tools():
            tools.append({
                "name": tool["function"]["name"],
                "description": tool["function"]["description"],
                "input_schema": tool["function"]["parameters"],
            })
        
        max_iterations = 5
        iteration = 0
        
        while iteration < max_iterations:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=2048,
                system=system_msg,
                messages=user_messages,
                tools=tools,
            )
            
            # Check for tool use
            if response.stop_reason == "tool_use":
                tool_results = []
                for content in response.content:
                    if content.type == "tool_use":
                        tool_name = content.name
                        tool_id = content.id
                        arguments = content.input
                        
                        # Execute tool
                        tool_result = self._call_tool(tool_name, arguments)
                        
                        tool_results.append({
                            "role": "user",
                            "content": [{
                                "type": "tool_result",
                                "tool_use_id": tool_id,
                                "content": tool_result,
                            }]
                        })
                
                user_messages.append({
                    "role": "assistant",
                    "content": response.content,
                })
                user_messages.extend(tool_results)
                
                iteration += 1
                continue
            
            # Return final response
            if response.content:
                text_content = next(
                    (block.text for block in response.content if hasattr(block, 'text')),
                    "I apologize, but I couldn't generate a response."
                )
                return text_content
        
        return "I'm having trouble processing that request. Please try rephrasing."
    
    def clear_history(self) -> None:
        """Clear conversation history (keeping system prompt)."""
        system_msg = self.conversation_history[0]
        self.conversation_history = [system_msg]
    
    def get_conversation_summary(self) -> str:
        """Get a summary of the conversation."""
        user_msgs = [msg.content for msg in self.conversation_history if msg.role == "user"]
        return f"Conversation has {len(user_msgs)} user messages."

