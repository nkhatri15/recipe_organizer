# API Costs & Free Alternatives

## OpenAI API Costs

### ❌ **OpenAI API is NOT Free**

OpenAI requires payment for API usage. However, it's very affordable:

### Pricing (as of 2024)

**GPT-4o-mini (Recommended - Default)**
- Input: $0.15 per 1M tokens
- Output: $0.60 per 1M tokens
- **Typical conversation**: $0.01-0.05 per session
- **Monthly estimate**: $1-5 for regular use

**GPT-4o**
- Input: $2.50 per 1M tokens
- Output: $10.00 per 1M tokens
- More expensive, better quality

**GPT-3.5-turbo**
- Input: $0.50 per 1M tokens
- Output: $1.50 per 1M tokens

### Cost Examples

**Example 1: Simple Recipe Search**
- Query: "Find recipes with chicken"
- Tokens: ~500 input, ~200 output
- Cost: ~$0.0001 (less than 1 cent)

**Example 2: Meal Plan Creation**
- Query: "Create a 3-day meal plan"
- Tokens: ~1000 input, ~800 output
- Cost: ~$0.0006 (less than 1 cent)

**Example 3: 100 Conversations**
- Average: 500 input + 300 output tokens each
- Total: 50K input + 30K output tokens
- Cost: ~$0.03 (3 cents)

### 💡 **Tips to Minimize Costs**

1. **Use GPT-4o-mini** (default) - Best value
2. **Be specific** - Shorter queries = lower costs
3. **Clear history** - Start fresh topics to avoid long contexts
4. **Batch requests** - Combine related questions

---

## Free Alternatives

### Option 1: Local LLM (100% Free, No API Key Needed)

Use a local LLM that runs on your computer:

**Recommended: Ollama**
```bash
# Install Ollama
# Windows: Download from https://ollama.com
# Or: winget install Ollama.Ollama

# Pull a model
ollama pull llama3.2:3b  # Small, fast
ollama pull mistral:7b    # Better quality

# Use in app (modify recipe_assistant.py)
```

**Benefits:**
- ✅ Completely free
- ✅ No internet required
- ✅ No API keys
- ✅ Privacy (everything local)
- ✅ No usage limits

**Drawbacks:**
- ⚠️ Requires good hardware (8GB+ RAM recommended)
- ⚠️ Slower than cloud APIs
- ⚠️ Lower quality than GPT-4

### Option 2: Free API Tiers

**Hugging Face Inference API** (Limited Free Tier)
- Free: 1000 requests/month
- Requires account
- Some models available

**Groq** (Very Fast, Free Tier)
- Free tier available
- Fast inference
- Limited requests

**Together AI** (Free Credits)
- $25 free credits for new users
- Good for testing

### Option 3: Hybrid Approach

Use local LLM for simple queries, cloud API for complex ones:

```python
# Simple queries → Local LLM (free)
# Complex meal planning → OpenAI (paid, but cheap)
```

---

## Recommended Setup

### For Most Users: **OpenAI GPT-4o-mini**
- Very affordable ($1-5/month)
- Best quality
- Easy setup
- Fast responses

### For Privacy-Conscious Users: **Local LLM (Ollama)**
- Completely free
- No data leaves your computer
- Works offline
- Requires good hardware

### For Budget Users: **Free Tier APIs**
- Limited but free
- Good for testing
- May hit rate limits

---

## Cost Comparison

| Solution | Cost | Quality | Speed | Privacy | Setup |
|----------|------|---------|-------|---------|-------|
| **OpenAI GPT-4o-mini** | $1-5/mo | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | Easy |
| **Local LLM (Ollama)** | Free | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | Medium |
| **Hugging Face** | Free (limited) | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ | Easy |
| **Groq** | Free (limited) | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | Easy |

---

## How to Use Local LLM Instead

I can modify the code to support Ollama (local LLM) so you don't need to pay for API calls. Would you like me to:

1. Add Ollama support to the assistant?
2. Make it the default option?
3. Allow switching between local and cloud?

This would make the assistant **completely free** to use!

---

## Summary

- **OpenAI**: Not free, but very cheap ($1-5/month for regular use)
- **Local LLM**: Free, but requires good hardware
- **Free APIs**: Limited free tiers available
- **Recommendation**: Start with OpenAI (it's very affordable), or use local LLM if you want 100% free

