# AI Assistant Setup Guide

## Overview

The Recipe Assistant now includes a conversational AI assistant that can:
- Create meal plans based on your requirements
- Answer questions about recipes
- Provide cooking advice and tips
- Have natural conversations
- Search your recipe database intelligently

## Setup

### 1. Install Dependencies

Choose one LLM provider:

**Option A: OpenAI (Recommended - Cost-effective)**
```bash
pip install openai
```

**Option B: Anthropic Claude**
```bash
pip install anthropic
```

### 2. Get API Key

**For OpenAI:**
1. Go to https://platform.openai.com/api-keys
2. Create an API key
3. Set environment variable: `export OPENAI_API_KEY="your-key-here"`
   - Or the app will prompt you to enter it

**For Anthropic:**
1. Go to https://console.anthropic.com/
2. Create an API key
3. Set environment variable: `export ANTHROPIC_API_KEY="your-key-here"`
   - Or the app will prompt you to enter it

### 3. Configure in App

The first time you use the AI Assistant:
1. Click "🤖 AI Assistant" button
2. Enter your API key when prompted
3. Choose your provider (OpenAI or Anthropic)
4. Start chatting!

## Features

### Meal Planning
- "Create a meal plan for 3 days with vegetarian options"
- "Plan my meals for the week focusing on quick recipes"
- "Give me a healthy meal plan with breakfast, lunch, and dinner"

### Recipe Search & Recommendations
- "Find me recipes with chicken"
- "What are some quick breakfast ideas?"
- "Suggest vegetarian pasta dishes"

### Cooking Advice
- "How should I cook this chicken recipe?"
- "What's a good substitute for eggs in baking?"
- "Can you give me tips for meal prep?"

### Conversational
- "What recipes do I have?"
- "Tell me about my pasta recipes"
- "Help me plan dinner for tonight"

## How It Works

The assistant uses:
1. **LLM** (OpenAI GPT-4 or Claude) for natural language understanding
2. **Embedding Search** to find relevant recipes
3. **Tools/Functions** (like MCP) to interact with your database
4. **Conversation Memory** to maintain context

## Cost Considerations

- **OpenAI GPT-4o-mini**: Very affordable (~$0.15 per 1M input tokens)
- **Anthropic Claude**: Competitive pricing
- Typical conversation: $0.01-0.05 per session

## Privacy

- All conversations are local to your app
- API calls only send:
  - Your query
  - Recipe search results (when needed)
- Your full recipe database is never sent

