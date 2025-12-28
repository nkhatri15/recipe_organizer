# 🤖 AI Recipe Assistant

## Overview

Your recipe app now has a **conversational AI assistant** (similar to MCP/Claude) that can help you with:
- 🍽️ **Meal Planning**: Create customized meal plans based on your requirements
- 🔍 **Recipe Discovery**: Find recipes using natural language
- 💡 **Cooking Advice**: Get tips, substitutions, and suggestions
- 📝 **Recipe Questions**: Ask about ingredients, cooking methods, and more
- 💬 **Natural Conversations**: Have interactive discussions about your recipes

## Key Features

### 1. **Intelligent Meal Planning**
Ask for meal plans with specific requirements:
- "Create a meal plan for 3 days with vegetarian options"
- "Plan my meals for the week focusing on quick recipes"
- "Give me a healthy meal plan with breakfast, lunch, and dinner"

### 2. **Smart Recipe Search**
The assistant uses semantic search to find recipes:
- "Find recipes with chicken"
- "What are some quick breakfast ideas?"
- "Suggest vegetarian pasta dishes"

### 3. **Conversational Interaction**
Have natural conversations:
- "What recipes do I have?"
- "Tell me about my pasta recipes"
- "Help me plan dinner for tonight"
- "Can you give me cooking tips for this recipe?"

### 4. **Context-Aware**
The assistant remembers your conversation:
- Follow-up questions work naturally
- Maintains context throughout the chat
- Understands references to previous messages

## How It Works

The assistant uses:

1. **LLM (Large Language Model)**
   - OpenAI GPT-4o-mini (default, cost-effective)
   - OR Anthropic Claude (alternative)

2. **Tool-Based Architecture (Similar to MCP)**
   - Tools/functions to interact with your recipe database
   - Semantic search using embeddings
   - Recipe retrieval and analysis

3. **Conversation Memory**
   - Maintains chat history
   - Remembers context across messages
   - Enables natural follow-up questions

## Setup Instructions

### Step 1: Install Dependencies

Choose one LLM provider:

**Option A: OpenAI (Recommended)**
```bash
pip install openai
```

**Option B: Anthropic Claude**
```bash
pip install anthropic
```

### Step 2: Get API Key

**For OpenAI:**
1. Visit https://platform.openai.com/api-keys
2. Create a new API key
3. Copy the key

**For Anthropic:**
1. Visit https://console.anthropic.com/
2. Create a new API key
3. Copy the key

### Step 3: Configure in App

**Method 1: Environment Variable (Recommended)**
```bash
# Windows PowerShell
$env:OPENAI_API_KEY="your-key-here"

# Or set permanently
[System.Environment]::SetEnvironmentVariable('OPENAI_API_KEY', 'your-key-here', 'User')
```

**Method 2: In-App Configuration**
1. Click "🤖 AI Assistant" button
2. Enter your API key when prompted
3. Choose provider (OpenAI or Anthropic)
4. Start chatting!

## Usage Examples

### Meal Planning
```
You: Create a meal plan for 3 days with vegetarian options

Assistant: I'll create a 3-day vegetarian meal plan using recipes from your database.
[Searching recipes...]
Here's your meal plan:

Day 1:
- Breakfast: Fluffy Pancakes
- Lunch: Grilled Chicken Salad (vegetarian version)
- Dinner: One-Pot Pasta
...
```

### Recipe Search
```
You: Find recipes with chicken

Assistant: I found several chicken recipes in your database:
- Grilled Chicken Salad (Lunch)
- [Lists recipes with details]

Would you like me to create a meal plan using these?
```

### Cooking Advice
```
You: How should I cook this chicken recipe?

Assistant: Based on your Grilled Chicken Salad recipe, here are some tips:
1. Marinate the chicken for at least 30 minutes
2. Grill over medium-high heat
3. Let rest before slicing
...
```

### Natural Conversation
```
You: What recipes do I have?

Assistant: You have 4 recipes in your database:
- Fluffy Pancakes (Breakfast)
- Grilled Chicken Salad (Lunch)
- Fruit & Nut Trail Mix (Snacks)
- One-Pot Pasta (Dinner)

Would you like me to help you plan meals with these?

You: Yes, create a week plan

Assistant: [Creates comprehensive meal plan]
```

## Architecture

```
User Message
    ↓
AI Assistant (LLM)
    ↓
Tool Selection (Function Calling)
    ├── search_recipes(query)
    ├── get_recipe_details(id)
    ├── list_recipes_by_category(category)
    └── list_all_recipes()
    ↓
Recipe Database (with Embeddings)
    ↓
Tool Results
    ↓
LLM Generates Response
    ↓
User sees conversational answer
```

## Cost Information

### OpenAI GPT-4o-mini (Default)
- **Very affordable**: ~$0.15 per 1M input tokens
- **Typical conversation**: $0.01-0.05 per session
- **Monthly estimate**: $1-5 for regular use

### Anthropic Claude
- Competitive pricing
- Similar cost range

**Note**: You only pay for what you use. No subscription required.

## Privacy & Security

✅ **Your data stays private**:
- Conversations are local to your app
- Only necessary information is sent to the API:
  - Your query/question
  - Recipe search results (when needed)
- Your full recipe database is **never** sent
- API keys are stored locally

✅ **Secure**:
- API keys can be stored as environment variables
- Or entered securely in-app (not saved to disk)

## Troubleshooting

### "AI Assistant is not configured"
- Install the LLM library: `pip install openai` (or `anthropic`)
- Set your API key (environment variable or in-app)

### "Failed to connect"
- Check your API key is correct
- Ensure you have internet connection
- Verify your API account has credits/quota

### Slow responses
- Normal for first query (model loading)
- Subsequent queries are faster
- Consider using a faster model (GPT-4o-mini)

### High costs
- GPT-4o-mini is very cost-effective
- Use shorter, more specific queries
- Clear conversation history when starting new topics

## Advanced Features

### Custom System Prompts
The assistant comes pre-configured with cooking expertise, but you can customize the behavior by modifying `recipe_assistant.py`.

### Multiple Providers
You can switch between OpenAI and Anthropic based on your preference or availability.

### Conversation History
The assistant maintains context throughout your session. Clear history to start fresh topics.

## Files

- `recipe_assistant.py` - Core AI assistant implementation
- `ui.py` - Chat interface integration
- `embedding_search.py` - Semantic search backend
- `db.py` - Database access

## Next Steps

1. Install dependencies: `pip install openai`
2. Get API key from OpenAI/Anthropic
3. Set environment variable or configure in-app
4. Click "🤖 AI Assistant" button
5. Start chatting!

Enjoy your AI-powered recipe assistant! 🎉

