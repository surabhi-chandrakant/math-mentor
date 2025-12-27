# 🏗️ Math Mentor - System Architecture

## Overview

Math Mentor is a production-grade multi-agent AI system that combines RAG (Retrieval-Augmented Generation), Human-in-the-Loop patterns, and persistent memory to solve JEE-style mathematics problems.

---

## System Components

### 1. Input Processing Layer

```
┌─────────────────────────────────────┐
│      Multimodal Input Handler       │
├─────────────────────────────────────┤
│  • Text Input (Direct)              │
│  • Image Input (OCR via Gemini)     │
│  • Audio Input (Ready for Whisper)  │
└─────────────────────────────────────┘
          ↓
┌─────────────────────────────────────┐
│       Input Validation Layer         │
├─────────────────────────────────────┤
│  • Format checking                  │
│  • Quality assessment               │
│  • Confidence scoring               │
└─────────────────────────────────────┘
```

**Technologies:**
- Streamlit file uploader
- Gemini 2.5 Flash (Vision)
- PIL for image processing

---

### 2. Agent Orchestration System

#### Agent 1: Parser Agent

**Input:** Raw text/OCR output  
**Output:** Structured JSON

```json
{
  "problem_text": "Solve 2x² + 7x + 3 = 0",
  "topic": "algebra",
  "variables": ["x"],
  "constraints": [],
  "needs_clarification": false,
  "confidence_score": 0.95
}
```

**Key Functions:**
- Text cleaning and normalization
- Topic classification (4 categories)
- Variable identification
- Constraint extraction
- Ambiguity detection

**Implementation:**
```python
def parser_agent(raw_input, input_type):
    model = genai.GenerativeModel(WORKING_MODEL)
    prompt = """Extract structured data from this math problem...
    Return JSON with: problem_text, topic, variables, constraints, 
    needs_clarification, confidence_score"""
    response = model.generate_content(prompt)
    return json.loads(response.text)
```

---

#### Agent 2: Intent Router Agent

**Input:** Parsed problem data  
**Output:** Solution strategy

```python
{
  "approach": "analytical",  # or "step_by_step"
  "tools_needed": ["calculator"],
  "estimated_steps": 4
}
```

**Decision Logic:**
- Problem complexity assessment
- Tool requirement analysis
- Strategy selection

---

#### Agent 3: RAG System

**Knowledge Base Structure:**

```python
KNOWLEDGE_BASE = {
    "algebra": [
        "Quadratic formula: x = (-b ± √(b²-4ac)) / 2a",
        "Factoring: a² - b² = (a+b)(a-b)",
        # ... 4 total items
    ],
    "probability": [
        "P(A∪B) = P(A) + P(B) - P(A∩B)",
        # ... 4 total items
    ],
    "calculus": [...],
    "linear_algebra": [...]
}
```

**Retrieval Process:**
1. Identify topic from parser output
2. Fetch relevant knowledge chunks
3. Return top-k most relevant items
4. Display sources in UI

**Enhancement Path:** Can upgrade to FAISS/Chroma for semantic search

---

#### Agent 4: Solver Agent

**Input:** Problem + RAG context + strategy  
**Output:** Step-by-step solution

**Prompt Engineering:**
```python
prompt = f"""
You are an expert math solver. Solve this problem step-by-step.

Problem: {parsed_data['problem_text']}
Topic: {parsed_data['topic']}
Relevant formulas: {context}

Provide:
1. Step-by-step solution
2. Final answer
3. Key formulas used
"""
```

**Output Format:**
- Clear step numbering
- Mathematical notation
- Intermediate results
- Final answer highlighted

---

#### Agent 5: Verifier Agent

**Input:** Original problem + solution  
**Output:** Verification report

```json
{
  "is_correct": true,
  "confidence": 0.92,
  "issues": [],
  "needs_human_review": false
}
```

**Verification Checks:**
1. Mathematical correctness
2. Unit consistency
3. Domain constraints (e.g., x > 0)
4. Edge cases
5. Common mistake patterns

**HITL Trigger:** `confidence < 0.7` or `needs_human_review: true`

---

#### Agent 6: Explainer Agent

**Input:** Solution + problem context  
**Output:** Student-friendly explanation

**Approach:**
- Pedagogical language
- Analogies and examples
- Step-by-step breakdown
- Common pitfall warnings

---

### 3. Human-in-the-Loop (HITL) System

```
┌─────────────────────────────────────┐
│         HITL Trigger Points          │
├─────────────────────────────────────┤
│  1. OCR confidence < 60%            │
│  2. Parser ambiguity detected       │
│  3. Verifier confidence < 70%       │
│  4. User manual re-check request    │
└─────────────────────────────────────┘
          ↓
┌─────────────────────────────────────┐
│        Human Review Interface        │
├─────────────────────────────────────┤
│  • Show problematic content         │
│  • Allow editing/correction         │
│  • Collect feedback reason          │
│  • Store correction pattern         │
└─────────────────────────────────────┘
          ↓
┌─────────────────────────────────────┐
│         Learning System              │
├─────────────────────────────────────┤
│  • Save to memory database          │
│  • Update correction patterns       │
│  • Improve future predictions       │
└─────────────────────────────────────┘
```

---

### 4. Memory System

**Database Schema:**

```sql
CREATE TABLE memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT,
    input_type TEXT,            -- 'text', 'image', 'audio'
    raw_input TEXT,             -- Original input
    parsed_question TEXT,       -- Structured question
    topic TEXT,                 -- Math topic
    solution TEXT,              -- Generated solution
    verification_status TEXT,   -- JSON verification report
    user_feedback TEXT,         -- 'correct', 'incorrect: reason'
    retrieved_context TEXT      -- RAG context used
);
```

**Query Patterns:**

```python
# Find similar solved problems
SELECT parsed_question, solution, verification_status 
FROM memory 
WHERE topic = ? 
AND user_feedback = 'correct'
ORDER BY timestamp DESC 
LIMIT 3
```

**Learning Mechanism:**
1. Store every interaction
2. Tag successful solutions
3. Retrieve on similar problems
4. Show "found similar" indicator
5. Reuse solution patterns

---

### 5. UI Components

```
┌─────────────────────────────────────────────────────┐
│                   Header & Title                     │
└─────────────────────────────────────────────────────┘
┌─────────────────┬───────────────────────────────────┐
│   Sidebar       │         Main Content              │
│                 │                                   │
│ • Model Info    │  ┌─────────────────────────────┐ │
│ • Input Mode    │  │   Input Area                │ │
│ • Memory Stats  │  │   - Text / Image / Audio    │ │
│                 │  └─────────────────────────────┘ │
│                 │  ┌─────────────────────────────┐ │
│ Agent Trace:    │  │   Processing Button         │ │
│ [Agent logs]    │  └─────────────────────────────┘ │
│                 │  ┌─────────────────────────────┐ │
│                 │  │   Results Tabs              │ │
│                 │  │   • Solution                │ │
│                 │  │   • Explanation             │ │
│                 │  │   • Context                 │ │
│                 │  │   • Verification            │ │
│                 │  └─────────────────────────────┘ │
│                 │  ┌─────────────────────────────┐ │
│                 │  │   Feedback Buttons          │ │
│                 │  │   ✅ ❌ 🔄                   │ │
│                 │  └─────────────────────────────┘ │
└─────────────────┴───────────────────────────────────┘
```

**Streamlit Implementation:**
- `st.sidebar` for controls
- `st.tabs()` for organized results
- `st.columns()` for layout
- `st.progress()` for confidence
- `st.session_state` for persistence

---

## Data Flow

### Complete Request Flow

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant Parser
    participant Router
    participant RAG
    participant Memory
    participant Solver
    participant Verifier
    participant Explainer
    participant DB

    User->>UI: Submit problem
    UI->>Parser: Raw input
    Parser->>Parser: Analyze & structure
    
    alt Low confidence
        Parser->>UI: Request clarification
        UI->>User: Show HITL prompt
        User->>UI: Provide correction
        UI->>Parser: Corrected input
    end
    
    Parser->>Router: Structured data
    Router->>Router: Select strategy
    Router->>RAG: Request context
    RAG-->>Router: Knowledge chunks
    Router->>Memory: Search similar
    Memory-->>Router: Past solutions
    Router->>Solver: Problem + context
    Solver->>Verifier: Solution
    
    alt Verification fails
        Verifier->>UI: Request review
        UI->>User: Show HITL prompt
        User->>Verifier: Approved/Rejected
    end
    
    Verifier->>Explainer: Verified solution
    Explainer->>UI: Final output
    UI->>User: Display results
    User->>UI: Provide feedback
    UI->>DB: Save to memory
```

---

## Scalability Considerations

### Current Design (v1.0)

| Component | Implementation | Limit |
|-----------|---------------|-------|
| RAG | In-memory dict | ~100 docs |
| Memory | SQLite | 100K+ records |
| Concurrent Users | Streamlit | 10-50 users |
| API Rate | Gemini Free | 1,500/day |

### Upgrade Path (v2.0)

| Component | Upgrade To | Benefit |
|-----------|-----------|---------|
| RAG | FAISS/Chroma | Semantic search, 1M+ docs |
| Memory | PostgreSQL | Better concurrency |
| Backend | FastAPI | 1000+ concurrent users |
| API | Gemini Paid | Unlimited requests |
| Cache | Redis | Faster retrieval |

---

## Error Handling

### Failure Points & Mitigations

1. **Model Not Available**
   - **Solution:** Auto-fallback to alternative models
   - **Implementation:** Try 10 model variations

2. **API Rate Limit**
   - **Solution:** Exponential backoff + retry
   - **User Feedback:** "High traffic, retrying..."

3. **Invalid JSON from LLM**
   - **Solution:** Multiple parsing attempts
   - **Fallback:** Extract with regex

4. **OCR Failure**
   - **Solution:** Manual text entry
   - **HITL:** User confirms/corrects

5. **Database Lock**
   - **Solution:** WAL mode + connection pooling
   - **Retry:** Up to 3 attempts

---

## Security Considerations

### API Key Management
- ✅ Environment variables only
- ✅ Never committed to git
- ✅ Streamlit secrets for deployment
- ✅ No client-side exposure

### User Data
- ✅ No personal information collected
- ✅ Problems stored anonymously
- ✅ SQLite file local only
- ✅ No cloud data upload

### Input Validation
- ✅ File size limits (10MB)
- ✅ File type validation
- ✅ Text length limits
- ✅ Sanitization of inputs

---

## Performance Optimization

### Current Optimizations

1. **Caching:**
   ```python
   @st.cache_resource
   def get_working_model():
       # Cache model initialization
   ```

2. **Session State:**
   ```python
   # Avoid re-initialization
   if 'memory_db' not in st.session_state:
       st.session_state.memory_db = init_db()
   ```

3. **Lazy Loading:**
   - Knowledge base loaded once
   - Database connection pooling
   - Image processing on-demand

### Future Optimizations

- [ ] Async agent execution
- [ ] Batch API requests
- [ ] Result caching (Redis)
- [ ] CDN for static assets
- [ ] Worker queue for heavy tasks

---

## Testing Strategy

### Unit Tests (Recommended)

```python
def test_parser_agent():
    input_text = "Solve x² + 5x + 6 = 0"
    result = parser_agent(input_text, "text")
    assert result['topic'] == 'algebra'
    assert 'x' in result['variables']
    assert result['confidence_score'] > 0.5

def test_rag_retrieval():
    context = retrieve_context("algebra")
    assert len(context) > 0
    assert "quadratic" in str(context).lower()
```

### Integration Tests

```python
def test_end_to_end():
    # Submit problem
    # Check all agents execute
    # Verify solution returned
    # Confirm memory saved
```

### Manual Testing Checklist

- [ ] Text input works
- [ ] Image upload works
- [ ] OCR extraction accurate
- [ ] HITL triggers appropriately
- [ ] Solution is correct
- [ ] Memory persists
- [ ] Feedback saves

---

## Monitoring & Observability

### Metrics to Track

1. **Performance:**
   - Response time per agent
   - Total solution time
   - API latency

2. **Quality:**
   - Solution accuracy rate
   - User feedback ratio (✅/❌)
   - HITL trigger frequency

3. **Usage:**
   - Problems solved/day
   - Topic distribution
   - Repeat users

### Logging

```python
import logging

logging.info(f"Parser: confidence={confidence}")
logging.warning(f"HITL triggered: {reason}")
logging.error(f"Agent failed: {error}")
```

---

## Technology Decisions

### Why Gemini 2.5 Flash?

- ✅ Free tier (1,500/day)
- ✅ Multimodal (text + images)
- ✅ Fast responses
- ✅ Good at math
- ✅ JSON mode support

### Why Streamlit?

- ✅ Rapid development
- ✅ Python-native
- ✅ Easy deployment
- ✅ Built-in state management
- ✅ Component ecosystem

### Why SQLite?

- ✅ Zero configuration
- ✅ File-based (portable)
- ✅ Sufficient for < 1M records
- ✅ ACID compliant
- ✅ Easy backup

---

## Deployment Architecture

### Streamlit Cloud

```
┌─────────────────────────────────────┐
│          CDN (Static Assets)         │
└─────────────────────────────────────┘
                 ↓
┌─────────────────────────────────────┐
│       Streamlit Cloud Server         │
│  • Python Runtime                   │
│  • Streamlit App                    │
│  • SQLite Database                  │
└─────────────────────────────────────┘
                 ↓
┌─────────────────────────────────────┐
│         Gemini API (Google)          │
│  • Model Inference                  │
│  • Free Tier Limits                 │
└─────────────────────────────────────┘
```

---

## Future Architecture (v2.0)

```
┌─────────────────────────────────────┐
│         Load Balancer (NGINX)        │
└─────────────────────────────────────┘
          ↓              ↓
┌──────────────┐   ┌──────────────┐
│  FastAPI     │   │  FastAPI     │
│  Instance 1  │   │  Instance 2  │
└──────────────┘   └──────────────┘
          ↓              ↓
┌─────────────────────────────────────┐
│           Redis Cache                │
└─────────────────────────────────────┘
          ↓
┌─────────────────────────────────────┐
│        PostgreSQL Database           │
│        (RDS/Managed)                 │
└─────────────────────────────────────┘
          ↓
┌─────────────────────────────────────┐
│      Vector DB (FAISS/Chroma)        │
└─────────────────────────────────────┘
```

---

**Last Updated:** December 27, 2024  
**Version:** 1.0  
**Status:** Production Ready