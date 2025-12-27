import streamlit as st

# THIS MUST BE FIRST - before any other Streamlit commands
st.set_page_config(page_title="Math Mentor", page_icon="🧮", layout="wide")

import google.generativeai as genai
from PIL import Image
import io
import json
import sqlite3
from datetime import datetime
import os
from pathlib import Path

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Get API key
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Check if API key exists
if not GEMINI_API_KEY:
    st.error("⚠️ GEMINI_API_KEY not found!")
    st.info("""
    **Please set your Gemini API key:**
    
    1. Get a free API key from: https://makersuite.google.com/app/apikey
    2. Create a `.env` file in the project root
    3. Add this line: `GEMINI_API_KEY=your_actual_key_here`
    4. Restart the app
    
    Or set it in Streamlit secrets for deployment.
    """)
    st.stop()

# Configure Gemini
try:
    genai.configure(api_key=GEMINI_API_KEY)
except Exception as e:
    st.error(f"Failed to configure Gemini: {str(e)}")
    st.stop()

# Try to find which model works
@st.cache_resource
def get_working_model():
    """Find which Gemini model is available"""
    model_names_to_try = [
        'models/gemini-2.5-flash',
        'models/gemini-2.0-flash',
        'models/gemini-flash-latest',
        'gemini-2.5-flash',
        'gemini-2.0-flash',
        'gemini-1.5-flash-latest',
        'gemini-1.5-flash',
        'gemini-1.5-pro-latest', 
        'gemini-1.5-pro',
        'gemini-pro',
        'models/gemini-1.5-flash-latest',
        'models/gemini-1.5-flash',
        'models/gemini-1.5-pro-latest',
        'models/gemini-1.5-pro',
        'models/gemini-pro',
    ]
    
    for model_name in model_names_to_try:
        try:
            model = genai.GenerativeModel(model_name)
            # Test it works
            response = model.generate_content("Say OK")
            if response.text:
                return model_name
        except:
            continue
    
    # If nothing works, list available models
    st.error("❌ Could not find a working model!")
    st.write("Available models:")
    try:
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                st.write(f"- {m.name}")
    except:
        pass
    st.stop()

WORKING_MODEL = get_working_model()

# Initialize session state
if 'memory_db' not in st.session_state:
    st.session_state.memory_db = 'math_mentor_memory.db'
    
if 'agent_trace' not in st.session_state:
    st.session_state.agent_trace = []

if 'retrieved_context' not in st.session_state:
    st.session_state.retrieved_context = []

# Initialize database
def init_db():
    conn = sqlite3.connect(st.session_state.memory_db)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS memory
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  timestamp TEXT,
                  input_type TEXT,
                  raw_input TEXT,
                  parsed_question TEXT,
                  topic TEXT,
                  solution TEXT,
                  verification_status TEXT,
                  user_feedback TEXT,
                  retrieved_context TEXT)''')
    conn.commit()
    conn.close()

init_db()

# Knowledge Base (simulated RAG)
KNOWLEDGE_BASE = {
    "algebra": [
        "Quadratic formula: x = (-b ± √(b²-4ac)) / 2a",
        "Factoring: a² - b² = (a+b)(a-b)",
        "Completing the square: x² + bx = (x + b/2)² - (b/2)²",
        "Common mistakes: forgetting ± in quadratic solutions"
    ],
    "probability": [
        "P(A∪B) = P(A) + P(B) - P(A∩B)",
        "Conditional probability: P(A|B) = P(A∩B) / P(B)",
        "Bayes theorem: P(A|B) = P(B|A)P(A) / P(B)",
        "Common mistakes: confusing P(A|B) with P(B|A)"
    ],
    "calculus": [
        "Power rule: d/dx(x^n) = nx^(n-1)",
        "Chain rule: d/dx(f(g(x))) = f'(g(x))·g'(x)",
        "Product rule: d/dx(uv) = u'v + uv'",
        "Limit definition: lim(h→0) [f(x+h)-f(x)]/h"
    ],
    "linear_algebra": [
        "Matrix multiplication: (AB)ij = Σk Aik·Bkj",
        "Determinant of 2x2: ad-bc for [[a,b],[c,d]]",
        "Inverse exists if determinant ≠ 0",
        "Common mistakes: matrix multiplication is not commutative"
    ]
}

# Agent 1: Parser Agent
def parser_agent(raw_input, input_type):
    st.session_state.agent_trace.append("🔍 Parser Agent: Analyzing input...")
    
    model = genai.GenerativeModel(WORKING_MODEL)
    
    prompt = f"""You are a Parser Agent. Analyze this math problem and extract:
1. Clean problem text
2. Topic (algebra/probability/calculus/linear_algebra)
3. Variables involved
4. Any constraints
5. Whether clarification is needed (true/false)

Input type: {input_type}
Raw input: {raw_input}

Return ONLY a valid JSON object with keys: problem_text, topic, variables, constraints, needs_clarification, confidence_score (0-1)"""

    try:
        response = model.generate_content(prompt)
        parsed = json.loads(response.text.strip().replace('```json', '').replace('```', ''))
        st.session_state.agent_trace.append(f"✅ Parser Agent: Confidence {parsed.get('confidence_score', 0.5):.2f}")
        return parsed
    except:
        return {
            "problem_text": raw_input,
            "topic": "general",
            "variables": [],
            "constraints": [],
            "needs_clarification": True,
            "confidence_score": 0.3
        }

# Agent 2: Intent Router Agent
def intent_router_agent(parsed_data):
    st.session_state.agent_trace.append("🎯 Intent Router: Determining solution strategy...")
    
    topic = parsed_data.get('topic', 'general')
    complexity = len(parsed_data.get('variables', []))
    
    strategy = {
        "approach": "analytical" if complexity <= 2 else "step_by_step",
        "tools_needed": ["calculator"] if "calculus" in topic else [],
        "estimated_steps": 3 + complexity
    }
    
    st.session_state.agent_trace.append(f"✅ Intent Router: Using {strategy['approach']} approach")
    return strategy

# Agent 3: RAG Retrieval
def retrieve_context(topic):
    st.session_state.agent_trace.append("📚 RAG: Retrieving relevant knowledge...")
    
    context = KNOWLEDGE_BASE.get(topic, KNOWLEDGE_BASE.get("algebra", []))
    st.session_state.retrieved_context = context
    
    st.session_state.agent_trace.append(f"✅ RAG: Retrieved {len(context)} relevant chunks")
    return context

# Agent 4: Solver Agent
def solver_agent(parsed_data, context, strategy):
    st.session_state.agent_trace.append("🧮 Solver Agent: Computing solution...")
    
    model = genai.GenerativeModel(WORKING_MODEL)
    
    prompt = f"""You are an expert math solver. Solve this problem step-by-step.

Problem: {parsed_data['problem_text']}
Topic: {parsed_data['topic']}
Relevant formulas: {chr(10).join(context)}

Provide:
1. Step-by-step solution
2. Final answer
3. Key formulas used

Be clear and educational."""

    response = model.generate_content(prompt)
    solution = response.text
    
    st.session_state.agent_trace.append("✅ Solver Agent: Solution generated")
    return solution

# Agent 5: Verifier Agent
def verifier_agent(parsed_data, solution):
    st.session_state.agent_trace.append("✓ Verifier Agent: Checking solution...")
    
    model = genai.GenerativeModel(WORKING_MODEL)
    
    prompt = f"""You are a Verifier Agent. Check this solution for:
1. Mathematical correctness
2. Unit consistency
3. Domain constraints
4. Edge cases

Problem: {parsed_data['problem_text']}
Solution: {solution}

Return JSON with: is_correct (true/false), confidence (0-1), issues (list), needs_human_review (true/false)"""

    try:
        response = model.generate_content(prompt)
        verification = json.loads(response.text.strip().replace('```json', '').replace('```', ''))
        
        status = "✅ VERIFIED" if verification.get('is_correct', False) else "⚠️ NEEDS REVIEW"
        st.session_state.agent_trace.append(f"{status} Verifier: Confidence {verification.get('confidence', 0):.2f}")
        return verification
    except:
        return {
            "is_correct": False,
            "confidence": 0.5,
            "issues": ["Unable to verify"],
            "needs_human_review": True
        }

# Agent 6: Explainer Agent
def explainer_agent(solution, parsed_data):
    st.session_state.agent_trace.append("📖 Explainer Agent: Creating student-friendly explanation...")
    
    model = genai.GenerativeModel(WORKING_MODEL)
    
    prompt = f"""You are a friendly math tutor. Explain this solution in a student-friendly way.

Problem: {parsed_data['problem_text']}
Solution: {solution}

Create a clear, step-by-step explanation that a JEE student can understand. Use analogies if helpful."""

    response = model.generate_content(prompt)
    explanation = response.text
    
    st.session_state.agent_trace.append("✅ Explainer Agent: Explanation ready")
    return explanation

# Memory functions
def save_to_memory(input_type, raw_input, parsed_data, solution, verification, feedback=""):
    conn = sqlite3.connect(st.session_state.memory_db)
    c = conn.cursor()
    c.execute('''INSERT INTO memory 
                 (timestamp, input_type, raw_input, parsed_question, topic, solution, 
                  verification_status, user_feedback, retrieved_context)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
              (datetime.now().isoformat(), input_type, raw_input, 
               parsed_data.get('problem_text', ''), parsed_data.get('topic', ''),
               solution, json.dumps(verification), feedback, 
               json.dumps(st.session_state.retrieved_context)))
    conn.commit()
    conn.close()

def search_memory(query_topic):
    conn = sqlite3.connect(st.session_state.memory_db)
    c = conn.cursor()
    c.execute('''SELECT parsed_question, solution, verification_status 
                 FROM memory 
                 WHERE topic = ? AND user_feedback = 'correct'
                 ORDER BY timestamp DESC LIMIT 3''', (query_topic,))
    results = c.fetchall()
    conn.close()
    return results

# OCR function using Gemini Vision
def extract_text_from_image(image):
    model = genai.GenerativeModel(WORKING_MODEL)
    
    prompt = """Extract the math problem text from this image. 
    If it's handwritten, do your best to interpret it accurately.
    Return ONLY the extracted text, nothing else.
    If you see mathematical notation, transcribe it clearly."""
    
    response = model.generate_content([prompt, image])
    return response.text.strip()

# Main UI
st.title("🧮 Math Mentor - Multimodal AI Math Tutor")
st.markdown("*Solve JEE-style math problems with AI-powered step-by-step explanations*")

# Show which model we're using
st.sidebar.success(f"✅ Using: {WORKING_MODEL}")

# Sidebar
with st.sidebar:
    st.header("⚙️ Settings")
    input_mode = st.radio("Input Mode", ["Text", "Image", "Audio"])
    
    st.markdown("---")
    st.header("📊 Memory Stats")
    conn = sqlite3.connect(st.session_state.memory_db)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM memory")
    count = c.fetchone()[0]
    st.metric("Problems Solved", count)
    conn.close()

# Main input area
col1, col2 = st.columns([2, 1])

with col1:
    st.header("📝 Input Your Math Problem")
    
    raw_input = ""
    extracted_text = ""
    
    if input_mode == "Text":
        raw_input = st.text_area("Type your math problem:", height=150, 
                                  placeholder="e.g., Solve the quadratic equation: x² + 5x + 6 = 0")
        extracted_text = raw_input
        
    elif input_mode == "Image":
        uploaded_file = st.file_uploader("Upload image (JPG/PNG)", type=['jpg', 'jpeg', 'png'])
        
        if uploaded_file:
            image = Image.open(uploaded_file)
            st.image(image, caption="Uploaded Image", use_container_width=True)
            
            with st.spinner("🔍 Extracting text from image..."):
                extracted_text = extract_text_from_image(image)
            
            st.success("Text extracted!")
            edited_text = st.text_area("Review and edit extracted text:", value=extracted_text, height=100)
            extracted_text = edited_text
            raw_input = extracted_text
            
    elif input_mode == "Audio":
        st.info("🎤 Audio input: Use Gemini API or Whisper. For demo, use text instead.")
        raw_input = st.text_area("Transcribed audio (demo):", height=100)
        extracted_text = raw_input

with col2:
    st.header("🤖 Agent Trace")
    trace_container = st.container()

# Process button
if st.button("🚀 Solve Problem", type="primary", disabled=not raw_input):
    st.session_state.agent_trace = []
    st.session_state.retrieved_context = []
    
    with st.spinner("Processing..."):
        # Agent pipeline
        parsed = parser_agent(raw_input, input_mode)
        
        # HITL check
        if parsed.get('needs_clarification') or parsed.get('confidence_score', 0) < 0.6:
            st.warning("⚠️ **Human-in-the-Loop Triggered**: Input needs clarification")
            clarification = st.text_input("Please clarify or confirm the problem:")
            if clarification:
                raw_input = clarification
                parsed = parser_agent(raw_input, input_mode)
        
        strategy = intent_router_agent(parsed)
        
        # Check memory for similar problems
        similar = search_memory(parsed.get('topic', 'general'))
        if similar:
            st.info(f"💡 Found {len(similar)} similar solved problems in memory")
        
        context = retrieve_context(parsed.get('topic', 'general'))
        solution = solver_agent(parsed, context, strategy)
        verification = verifier_agent(parsed, solution)
        explanation = explainer_agent(solution, parsed)
    
    # Display results
    st.markdown("---")
    st.header("📊 Results")
    
    tab1, tab2, tab3, tab4 = st.tabs(["Solution", "Explanation", "Retrieved Context", "Verification"])
    
    with tab1:
        st.markdown("### 🎯 Solution")
        st.markdown(solution)
        
        # Confidence indicator
        conf = verification.get('confidence', 0.5)
        st.progress(conf)
        st.caption(f"Confidence: {conf:.0%}")
    
    with tab2:
        st.markdown("### 📖 Student-Friendly Explanation")
        st.markdown(explanation)
    
    with tab3:
        st.markdown("### 📚 Retrieved Knowledge")
        for idx, chunk in enumerate(st.session_state.retrieved_context, 1):
            st.markdown(f"{idx}. {chunk}")
    
    with tab4:
        st.markdown("### ✓ Verification Report")
        st.json(verification)
        
        if verification.get('needs_human_review'):
            st.warning("⚠️ This solution needs human review")
    
    # Feedback section
    st.markdown("---")
    st.subheader("💬 Feedback")
    col_a, col_b, col_c = st.columns(3)
    
    with col_a:
        if st.button("✅ Correct", use_container_width=True):
            save_to_memory(input_mode, raw_input, parsed, solution, verification, "correct")
            st.success("Thank you! Saved to memory.")
    
    with col_b:
        if st.button("❌ Incorrect", use_container_width=True):
            comment = st.text_input("What's wrong?")
            if comment:
                save_to_memory(input_mode, raw_input, parsed, solution, verification, f"incorrect: {comment}")
                st.warning("Feedback saved. We'll learn from this!")
    
    with col_c:
        if st.button("🔄 Re-check", use_container_width=True):
            st.info("HITL: Re-verification requested")

# Update trace in sidebar
with trace_container:
    for trace in st.session_state.agent_trace:
        st.text(trace)

# Footer
st.markdown("---")
st.caption("Built with Gemini Pro (Free Tier) | Math Mentor v1.0")