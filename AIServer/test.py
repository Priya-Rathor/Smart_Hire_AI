import sys, os
sys.dont_write_bytecode = True

import time
import requests
import streamlit as st
import pandas as pd
from datetime import datetime

# API Configuration
API_BASE_URL = "http://127.0.0.1:8000"

# Welcome message
welcome_message = """
## 🎯 Resume Screening AI Assistant

Welcome to your intelligent resume screening companion! This advanced RAG (Retrieval-Augmented Generation) pipeline is designed to revolutionize your hiring process by efficiently matching candidates with job requirements.

### ✨ Key Features
- **Smart Resume Matching**: Advanced similarity search to find the best candidates
- **Flexible Search Options**: Semantic search or filter-based queries
- **Customizable Results**: Choose how many resumes to review (1-20)
- **Multi-Agent System**: 10 specialized agents working together
- **File Upload Support**: Upload PDF resumes for instant indexing

### 🚀 Quick Start Guide
1. **Upload Resumes**: Drag and drop PDF files in the sidebar
2. **Adjust Preferences**: Choose how many resumes to search
3. **Start Searching**: Enter a job description or specific criteria

> 💡 **Tip**: Use natural language like "Python developer with 3+ years" or "all resumes with 1+ year of experience"
"""

info_message = """
## 📋 Detailed Information

### 🔧 Search Types

**Semantic Search:**
- Natural language job descriptions
- Similarity-based matching using embeddings
- Query expansion for better results

**Filter Search:**
- Specific criteria (experience, skills, location)
- Structured queries with exact matches
- Combined filters for precise results

### 📁 File Upload Guidelines

**Supported Formats:**
- **PDF Files**: Individual resume files (automatically processed)

**Upload Process:**
- Files are extracted and structured by AI
- Embeddings generated for semantic search
- Indexed in vector database for fast retrieval

### ⚙️ Technical Specifications

- **Embedding Model**: all-MiniLM-L6-v2
- **Vector Store**: FAISS with L2 distance
- **LLM**: Gemini 2.5 Flash
- **Agents**: 10 specialized AI agents
"""

about_message = """
## 👨‍💻 About This Project

This application uses a Multi-Agent RAG system with specialized agents for different tasks:

### 🤖 Agent Architecture
- **PDFExtractionAgent**: Extracts text from PDF resumes
- **ResumeStructuringAgent**: Structures raw text into fields
- **StorageAgent**: Manages CSV-based resume storage
- **EmbeddingAgent**: Generates vector embeddings
- **VectorStoreAgent**: Handles FAISS vector operations
- **QueryExpansionAgent**: Expands queries for better recall
- **QueryUnderstandingAgent**: Determines search type
- **FilterAgent**: Applies structured filters
- **RankingAgent**: Ranks and orders results
- **ResumeParserAgent**: Parses structured fields

### 🌟 Key Technologies
- FastAPI backend with async processing
- Multi-agent orchestration system
- Hybrid search (semantic + filter)
- Real-time embedding generation

---
**Powered by FastAPI + Streamlit**
"""

# Page configuration
st.set_page_config(
    page_title="Resume Screening AI", 
    page_icon="🎯", 
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        padding: 1rem;
        border-radius: 10px;
        margin-bottom: 2rem;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
    }
    .main-header h1 {
        color: white;
        text-align: center;
        margin: 0;
        font-size: 2.5rem;
        font-weight: 600;
    }
    .metric-container {
        background: white;
        padding: 1rem;
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        margin: 0.5rem 0;
    }
    .success-message {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        padding: 1rem;
        border-radius: 8px;
        margin: 1rem 0;
    }
    .stButton > button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border: none;
        border-radius: 8px;
        padding: 0.5rem 1rem;
        font-weight: 500;
        transition: all 0.3s ease;
    }
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(0,0,0,0.2);
    }
    .result-card {
        background: #f8f9fa;
        padding: 1rem;
        border-radius: 8px;
        margin: 0.5rem 0;
        border-left: 4px solid #667eea;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.markdown("""
<div class="main-header">
    <h1>🎯 Resume Screening AI Assistant</h1>
</div>
""", unsafe_allow_html=True)

# Initialize session state
if "chat_history" not in st.session_state:
    st.session_state.chat_history = [{"role": "assistant", "content": welcome_message}]

if "total_resumes" not in st.session_state:
    st.session_state.total_resumes = 0

if "last_search_results" not in st.session_state:
    st.session_state.last_search_results = None

# Helper functions
def check_api_health():
    """Check if API is running"""
    try:
        response = requests.get(f"{API_BASE_URL}/health", timeout=5)
        return response.status_code == 200
    except:
        return False

def get_stats():
    """Get system statistics from API"""
    try:
        response = requests.get(f"{API_BASE_URL}/stats", timeout=5)
        if response.status_code == 200:
            return response.json()
        return None
    except:
        return None

def upload_resume(file):
    """Upload resume to API"""
    try:
        files = {"file": (file.name, file.getvalue(), "application/pdf")}
        response = requests.post(f"{API_BASE_URL}/upload_resume/", files=files, timeout=60)
        return response.json() if response.status_code == 200 else {"error": response.json().get("error", "Upload failed")}
    except Exception as e:
        return {"error": str(e)}

def search_resumes(query, top_k=5):
    """Search resumes using API"""
    try:
        params = {"query": query, "top_k": top_k}
        response = requests.post(f"{API_BASE_URL}/search_resume/", params=params, timeout=60)
        if response.status_code == 200:
            return response.json()
        return {"error": response.json().get("error", "Search failed")}
    except Exception as e:
        return {"error": str(e)}

def clear_conversation():
    """Clear chat history"""
    st.session_state.chat_history = [{"role": "assistant", "content": welcome_message}]
    st.session_state.last_search_results = None

# Sidebar
with st.sidebar:
    st.markdown("### 🤖 AI Configuration")
    
    # Model selection (display only, backend uses Gemini)
    model_display = st.selectbox(
        "Model", 
        options=["gemini-2.5-flash (Backend)"],
        index=0,
        disabled=True,
        help="Backend uses Gemini 2.5 Flash model"
    )
    
 
    st.markdown("### 📁 Data Management")
    
    uploaded_files = st.file_uploader(
        "Upload Resume Files", 
        type=["pdf"], 
        accept_multiple_files=True,
        help="Upload PDF resume files for processing"
    )
    
    if uploaded_files:
        if st.button("🚀 Process Uploaded Files", use_container_width=True):
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            for idx, file in enumerate(uploaded_files):
                status_text.text(f'Processing {file.name}...')
                progress_bar.progress((idx + 1) / len(uploaded_files))
                
                result = upload_resume(file)
                
                if "error" in result:
                    st.error(f"❌ Error: {result['error']}")
                else:
                    st.success(f"✅ Uploaded: {file.name} (ID: {result['id']})")
                
                time.sleep(0.5)
            
            status_text.text('✅ All files processed!')
            progress_bar.progress(1.0)
            
            # Refresh stats
            stats = get_stats()
            if stats:
                st.session_state.total_resumes = stats.get("total_resumes_indexed", 0)
            
            time.sleep(2)
            st.rerun()
    
    if st.button("🗑️ Clear Conversation", use_container_width=True):
        clear_conversation()
        st.rerun()
    
    # Statistics
    st.markdown("### 📊 Database Statistics")
    
    stats = get_stats()
    if stats:
        st.session_state.total_resumes = stats.get("total_resumes_indexed", 0)
        
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Total Resumes", stats.get("total_resumes_indexed", 0))
        with col2:
            st.metric("Active Agents", stats.get("available_agents", 10))
    else:
        st.warning("⚠️ Unable to fetch statistics")
    
    # Information tabs
    tab1, tab2, tab3 = st.tabs(["ℹ️ Help", "🔧 Features", "👨‍💻 About"])
    
    with tab1:
        st.markdown(info_message)
    
    with tab2:
        st.markdown("""
        **🎯 Search Capabilities:**
        - Job description matching
        - Experience-based filtering
        - Skills and location filtering
        - Semantic similarity search
        
        **📋 Analysis Features:**
        - Structured field extraction
        - Multi-agent processing
        - Query expansion
        - Intelligent ranking
        """)
    
    with tab3:
        st.markdown(about_message)

# Check API health
if not check_api_health():
    st.error("❌ Cannot connect to API server. Please ensure the FastAPI backend is running on http://127.0.0.1:8000")
    st.code("python your_fastapi_file.py", language="bash")
    st.stop()
else:
    st.success("✅ Connected to API server")

# Main chat interface
user_query = st.chat_input("💬 Type your job description or question here...", key="user_input")

# Display chat history
for message in st.session_state.chat_history:
    if message["role"] == "assistant":
        with st.chat_message("assistant", avatar="🤖"):
            st.markdown(message["content"])
    else:
        with st.chat_message("user", avatar="👤"):
            st.markdown(message["content"])

# Handle user input
if user_query:
    # Add user message to chat
    st.session_state.chat_history.append({"role": "user", "content": user_query})
    
    with st.chat_message("user", avatar="👤"):
        st.markdown(user_query)
    
    # Process query
    with st.chat_message("assistant", avatar="🤖"):
        start_time = time.time()
        
        with st.spinner(f"🔍 Searching through {st.session_state.total_resumes} resumes..."):
            results = search_resumes(user_query, st.session_state.num_resumes)
        
        end_time = time.time()
        processing_time = round(end_time - start_time, 2)
        
        if "error" in results:
            response = f"❌ Error: {results['error']}"
            st.error(response)
        else:
            st.session_state.last_search_results = results
            
            search_type = results.get("search_type", "semantic")
            top_results = results.get("top_results", [])
            queries = results.get("queries", [user_query])
            
            # Generate response
            if len(top_results) == 0:
                response = "No matching resumes found. Try adjusting your search criteria or uploading more resumes."
                st.warning(response)
            else:
                response = f"""
### 🎯 Search Results ({len(top_results)} candidates found)

**Search Type:** {search_type.upper()}  
**Processing Time:** {processing_time}s  
**Query Variations:** {len(queries)}

---

"""
                
                if search_type == "filter":
                    criteria = results.get("filter_criteria", {})
                    response += f"**Applied Filters:** {criteria}\n\n"
                
                for idx, result in enumerate(top_results, 1):
                    response += f"""
#### 👤 Candidate {idx}: {result.get('Name', 'N/A')}

- **ID:** {result.get('ID', 'N/A')}
- **Email:** {result.get('Email', 'N/A')}
- **Phone:** {result.get('Phone', 'N/A')}
- **Location:** {result.get('Location', 'N/A')}
- **Job Title:** {result.get('Job_Title', 'N/A')}
- **Experience:** {result.get('Experience', 'N/A')}
- **Education:** {result.get('Last_Education', 'N/A')}
- **Skills:** {result.get('Skills', 'N/A')[:100]}{'...' if len(result.get('Skills', '')) > 100 else ''}

---
"""
                
                st.markdown(response)
                
                # Display statistics
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.success(f"✅ {len(top_results)} resumes analyzed")
                with col2:
                    st.info(f"⏱️ {processing_time}s processing time")
                with col3:
                    st.info(f"🎯 {search_type} search")
                
                # Display results table
                if top_results:
                    st.markdown("### 📊 Detailed Results Table")
                    df = pd.DataFrame(top_results)
                    st.dataframe(
                        df,
                        use_container_width=True,
                        hide_index=True
                    )
                    
                    # Download option
                    csv = df.to_csv(index=False)
                    st.download_button(
                        label="📥 Download Results as CSV",
                        data=csv,
                        file_name=f"search_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                        mime="text/csv",
                    )
        
        # Add to chat history
        st.session_state.chat_history.append({"role": "assistant", "content": response})

# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666;'>
    <p>Powered by Multi-Agent RAG System | FastAPI + Streamlit | 10 AI Agents Working Together</p>
</div>
""", unsafe_allow_html=True)