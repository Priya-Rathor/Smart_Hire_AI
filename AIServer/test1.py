# Install required packages:
# pip install langgraph langchain langchain-core

# Add these imports at the top of your existing code:
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
import operator
from fastapi import FastAPI, UploadFile, File, Query
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from google import genai
import fitz
import os
import tempfile
import csv
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv
from typing import List, Dict, Optional, Any
from abc import ABC, abstractmethod
import traceback
from dataclasses import dataclass
from enum import Enum
import re
import json

# ============================================================================
# LANGGRAPH STATE DEFINITIONS
# ============================================================================

class ResumeProcessingState(TypedDict):
    """State for resume upload workflow"""
    file_path: str
    raw_text: str
    structured_text: str
    resume_id: int
    embedding: Optional[np.ndarray]
    status: str
    error: Optional[str]
    messages: Annotated[list, operator.add]

class ResumeSearchState(TypedDict):
    """State for resume search workflow"""
    query: str
    top_k: Optional[int]
    query_data: Dict
    query_type: str
    all_resumes: List[Dict]
    filtered_ids: List[int]
    search_results: List[tuple]
    ranked_results: List[int]
    final_results: Dict
    status: str
    error: Optional[str]
    messages: Annotated[list, operator.add]

# ============================================================================
# LANGGRAPH WORKFLOW BUILDER
# ============================================================================

class LangGraphWorkflowBuilder:
    """Builder class for creating LangGraph workflows"""
    
    def __init__(self, orchestrator):
        self.orchestrator = orchestrator
        
    def build_resume_processing_workflow(self) -> StateGraph:
        """Build workflow for processing resume uploads"""
        
        workflow = StateGraph(ResumeProcessingState)
        
        # Define nodes
        def extract_text_node(state: ResumeProcessingState) -> ResumeProcessingState:
            """Node: Extract text from PDF"""
            try:
                raw_text = self.orchestrator.extraction_agent.execute(state["file_path"])
                return {
                    **state,
                    "raw_text": raw_text,
                    "status": "text_extracted",
                    "messages": ["PDF text extraction completed"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error extracting text: {str(e)}"]
                }
        
        def structure_resume_node(state: ResumeProcessingState) -> ResumeProcessingState:
            """Node: Structure resume with LLM"""
            try:
                structured_text = self.orchestrator.structuring_agent.execute(state["raw_text"])
                return {
                    **state,
                    "structured_text": structured_text,
                    "status": "structured",
                    "messages": ["Resume structuring completed"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error structuring resume: {str(e)}"]
                }
        
        def save_resume_node(state: ResumeProcessingState) -> ResumeProcessingState:
            """Node: Save resume to storage"""
            try:
                resume_id = self.orchestrator.storage_agent.execute(state["structured_text"])
                return {
                    **state,
                    "resume_id": resume_id,
                    "status": "saved",
                    "messages": [f"Resume saved with ID: {resume_id}"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error saving resume: {str(e)}"]
                }
        
        def create_embedding_node(state: ResumeProcessingState) -> ResumeProcessingState:
            """Node: Create and store embedding"""
            try:
                embedding = self.orchestrator.embedding_agent.execute(state["structured_text"])
                self.orchestrator.vector_store_agent.execute(embedding, state["resume_id"])
                return {
                    **state,
                    "embedding": embedding,
                    "status": "completed",
                    "messages": ["Embedding created and stored"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error creating embedding: {str(e)}"]
                }
        
        def check_status(state: ResumeProcessingState) -> str:
            """Conditional edge: Check if error occurred"""
            return "error" if state["status"] == "error" else "continue"
        
        # Add nodes
        workflow.add_node("extract_text", extract_text_node)
        workflow.add_node("structure_resume", structure_resume_node)
        workflow.add_node("save_resume", save_resume_node)
        workflow.add_node("create_embedding", create_embedding_node)
        
        # Add edges
        workflow.set_entry_point("extract_text")
        workflow.add_conditional_edges(
            "extract_text",
            check_status,
            {"continue": "structure_resume", "error": END}
        )
        workflow.add_conditional_edges(
            "structure_resume",
            check_status,
            {"continue": "save_resume", "error": END}
        )
        workflow.add_conditional_edges(
            "save_resume",
            check_status,
            {"continue": "create_embedding", "error": END}
        )
        workflow.add_edge("create_embedding", END)
        
        return workflow.compile()
    
    def build_search_workflow(self) -> StateGraph:
        """Build workflow for resume search"""
        
        workflow = StateGraph(ResumeSearchState)
        
        # Define nodes
        def analyze_query_node(state: ResumeSearchState) -> ResumeSearchState:
            """Node: Analyze query with UniversalQueryAgent"""
            try:
                query_data = self.orchestrator.query_agent.execute(state["query"])
                query_type = query_data.get("query_type", "semantic")
                
                # Handle top_k
                top_k = state.get("top_k")
                if top_k is None:
                    if query_data.get("top_k"):
                        top_k = query_data["top_k"]
                    else:
                        top_k = 10000
                elif query_data.get("top_k"):
                    top_k = query_data["top_k"]
                
                return {
                    **state,
                    "query_data": query_data,
                    "query_type": query_type,
                    "top_k": top_k,
                    "status": "query_analyzed",
                    "messages": [f"Query analyzed as: {query_type}"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error analyzing query: {str(e)}"]
                }
        
        def load_resumes_node(state: ResumeSearchState) -> ResumeSearchState:
            """Node: Load all resumes"""
            try:
                all_resumes = self.orchestrator.storage_agent.load_all_resumes()
                return {
                    **state,
                    "all_resumes": all_resumes,
                    "status": "resumes_loaded",
                    "messages": [f"Loaded {len(all_resumes)} resumes"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error loading resumes: {str(e)}"]
                }
        
        def filter_resumes_node(state: ResumeSearchState) -> ResumeSearchState:
            """Node: Apply filters"""
            try:
                filter_criteria = state["query_data"].get("filter_criteria", {})
                filtered_ids = self.orchestrator.filter_agent.execute(
                    state["all_resumes"], 
                    filter_criteria
                )
                return {
                    **state,
                    "filtered_ids": filtered_ids,
                    "status": "filtered",
                    "messages": [f"Filtered to {len(filtered_ids)} resumes"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error filtering: {str(e)}"]
                }
        
        def semantic_search_node(state: ResumeSearchState) -> ResumeSearchState:
            """Node: Perform semantic search"""
            try:
                query_embedding = self.orchestrator.embedding_agent.execute(state["query"])
                top_k = min(state["top_k"], 50) if state["top_k"] < 10000 else 50
                search_results = self.orchestrator.vector_store_agent.search(
                    query_embedding, 
                    top_k
                )
                return {
                    **state,
                    "search_results": search_results,
                    "status": "searched",
                    "messages": [f"Semantic search returned {len(search_results)} results"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error in semantic search: {str(e)}"]
                }
        
        def rank_results_node(state: ResumeSearchState) -> ResumeSearchState:
            """Node: Rank results"""
            try:
                filter_criteria = state["query_data"].get("filter_criteria", {})
                
                if filter_criteria:
                    filtered_ids = self.orchestrator.filter_agent.execute(
                        state["all_resumes"],
                        filter_criteria
                    )
                    candidate_resumes = [r for r in state["all_resumes"] if int(r["id"]) in filtered_ids]
                else:
                    candidate_resumes = state["all_resumes"]
                
                query_embedding = self.orchestrator.embedding_agent.execute(state["query"])
                
                results_dict = {}
                for resume in candidate_resumes:
                    rid = int(resume["id"])
                    resume_embedding = self.orchestrator.embedding_agent.execute(resume["resume"])
                    distance = np.linalg.norm(query_embedding - resume_embedding)
                    results_dict[rid] = float(distance)
                
                top_k = state["top_k"] if state["top_k"] < 10000 else len(results_dict)
                ranked_results = self.orchestrator.ranking_agent.execute(results_dict, top_k)
                
                return {
                    **state,
                    "ranked_results": ranked_results,
                    "status": "ranked",
                    "messages": [f"Ranked top {len(ranked_results)} results"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error ranking: {str(e)}"]
                }
        
        def llm_processing_node(state: ResumeSearchState) -> ResumeSearchState:
            """Node: Process with LLM for special queries"""
            try:
                result = self.orchestrator.llm_agent.execute(
                    state["query_type"],
                    state["all_resumes"],
                    state["query_data"],
                    state["query"]
                )
                return {
                    **state,
                    "final_results": result,
                    "status": "completed",
                    "messages": ["LLM processing completed"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error in LLM processing: {str(e)}"]
                }
        
        def format_filter_results_node(state: ResumeSearchState) -> ResumeSearchState:
            """Node: Format filter results"""
            try:
                top_k = state["top_k"]
                filtered_ids = state["filtered_ids"]
                
                if top_k < 10000:
                    filtered_ids = filtered_ids[:top_k]
                
                table_results = []
                for row in state["all_resumes"]:
                    rid = int(row["id"])
                    if rid in filtered_ids:
                        fields = self.orchestrator.parser_agent.execute(row["resume"])
                        table_results.append({
                            "ID": rid,
                            "Name": fields.get("Name", ""),
                            "Email": fields.get("Email", ""),
                            "Phone": fields.get("Phone", ""),
                            "Location": fields.get("Location", ""),
                            "Gender": fields.get("Gender", ""),
                            "Job_Title": fields.get("Job Title", ""),
                            "Experience": fields.get("Experience (in years)", ""),
                            "Last_Education": fields.get("Last Education", ""),
                            "School_Name": fields.get("School Name", ""),
                            "Skills": fields.get("Skills", ""),
                            "Previous_Companies": fields.get("Previous Companies", ""),
                            "Projects": fields.get("Projects", ""),
                            "Certifications": fields.get("Certifications", ""),
                            "Domain_Expertise": fields.get("Domain Expertise", ""),
                            "Tools": fields.get("Tools", ""),
                        })
                
                final_results = {
                    "query_type": "filter",
                    "query": state["query"],
                    "filter_criteria": state["query_data"].get("filter_criteria", {}),
                    "top_results": table_results,
                    "total_matches": len(state["filtered_ids"]),
                    "showing": len(table_results)
                }
                
                return {
                    **state,
                    "final_results": final_results,
                    "status": "completed",
                    "messages": ["Filter results formatted"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error formatting results: {str(e)}"]
                }
        
        def format_ranking_results_node(state: ResumeSearchState) -> ResumeSearchState:
            """Node: Format ranking results"""
            try:
                table_results = []
                for row in state["all_resumes"]:
                    rid = int(row["id"])
                    if rid in state["ranked_results"]:
                        fields = self.orchestrator.parser_agent.execute(row["resume"])
                        table_results.append({
                            "ID": rid,
                            "Rank": state["ranked_results"].index(rid) + 1,
                            "Name": fields.get("Name", ""),
                            "Email": fields.get("Email", ""),
                            "Phone": fields.get("Phone", ""),
                            "Location": fields.get("Location", ""),
                            "Job_Title": fields.get("Job Title", ""),
                            "Experience": fields.get("Experience (in years)", ""),
                            "Last_Education": fields.get("Last Education", ""),
                            "School_Name": fields.get("School Name", ""),
                            "Skills": fields.get("Skills", ""),
                            "Projects": fields.get("Projects", ""),
                        })
                
                table_results.sort(key=lambda x: x["Rank"])
                
                final_results = {
                    "query_type": "ranking",
                    "query": state["query"],
                    "filter_criteria": state["query_data"].get("filter_criteria", {}),
                    "top_results": table_results,
                    "total_candidates": len(state["all_resumes"]),
                    "showing": len(table_results)
                }
                
                return {
                    **state,
                    "final_results": final_results,
                    "status": "completed",
                    "messages": ["Ranking results formatted"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error formatting ranking results: {str(e)}"]
                }
        
        def format_semantic_results_node(state: ResumeSearchState) -> ResumeSearchState:
            """Node: Format semantic search results"""
            try:
                top_ids = [rid for rid, _ in state["search_results"]]
                
                table_results = []
                for row in state["all_resumes"]:
                    rid = int(row["id"])
                    if rid in top_ids:
                        fields = self.orchestrator.parser_agent.execute(row["resume"])
                        table_results.append({
                            "ID": rid,
                            "Name": fields.get("Name", ""),
                            "Email": fields.get("Email", ""),
                            "Phone": fields.get("Phone", ""),
                            "Location": fields.get("Location", ""),
                            "Job_Title": fields.get("Job Title", ""),
                            "Experience": fields.get("Experience (in years)", ""),
                            "Last_Education": fields.get("Last Education", ""),
                            "School_Name": fields.get("School Name", ""),
                            "Skills": fields.get("Skills", ""),
                            "Projects": fields.get("Projects", ""),
                        })
                
                table_results.sort(key=lambda x: top_ids.index(x["ID"]))
                
                final_results = {
                    "query_type": "semantic",
                    "query": state["query"],
                    "top_results": table_results,
                    "showing": len(table_results)
                }
                
                return {
                    **state,
                    "final_results": final_results,
                    "status": "completed",
                    "messages": ["Semantic results formatted"]
                }
            except Exception as e:
                return {
                    **state,
                    "status": "error",
                    "error": str(e),
                    "messages": [f"Error formatting semantic results: {str(e)}"]
                }
        
        def route_by_query_type(state: ResumeSearchState) -> str:
            """Conditional edge: Route based on query type"""
            if state["status"] == "error":
                return "error"
            
            query_type = state["query_type"]
            
            if query_type == "filter":
                return "filter"
            elif query_type == "ranking":
                return "ranking"
            elif query_type == "semantic":
                return "semantic"
            else:  # summary, comparison, meta, list_names, summary_all, summary_by_category
                return "llm"
        
        # Add nodes
        workflow.add_node("analyze_query", analyze_query_node)
        workflow.add_node("load_resumes", load_resumes_node)
        workflow.add_node("filter_resumes", filter_resumes_node)
        workflow.add_node("semantic_search", semantic_search_node)
        workflow.add_node("rank_results", rank_results_node)
        workflow.add_node("llm_processing", llm_processing_node)
        workflow.add_node("format_filter_results", format_filter_results_node)
        workflow.add_node("format_ranking_results", format_ranking_results_node)
        workflow.add_node("format_semantic_results", format_semantic_results_node)
        
        # Add edges
        workflow.set_entry_point("analyze_query")
        workflow.add_edge("analyze_query", "load_resumes")
        workflow.add_conditional_edges(
            "load_resumes",
            route_by_query_type,
            {
                "filter": "filter_resumes",
                "ranking": "rank_results",
                "semantic": "semantic_search",
                "llm": "llm_processing",
                "error": END
            }
        )
        workflow.add_edge("filter_resumes", "format_filter_results")
        workflow.add_edge("rank_results", "format_ranking_results")
        workflow.add_edge("semantic_search", "format_semantic_results")
        workflow.add_edge("format_filter_results", END)
        workflow.add_edge("format_ranking_results", END)
        workflow.add_edge("format_semantic_results", END)
        workflow.add_edge("llm_processing", END)
        
        return workflow.compile()

# ============================================================================
# ENHANCED ORCHESTRATOR WITH LANGGRAPH
# ============================================================================

# Add this method to your existing ResumeSystemOrchestrator class:

def _add_langgraph_support(self):
    """Add LangGraph workflow support to orchestrator"""
    self.workflow_builder = LangGraphWorkflowBuilder(self)
    self.upload_workflow = self.workflow_builder.build_resume_processing_workflow()
    self.search_workflow = self.workflow_builder.build_search_workflow()
    print("[ORCHESTRATOR] LangGraph workflows initialized")

def process_resume_with_langgraph(self, file_path: str) -> Dict:
    """Process resume using LangGraph workflow"""
    print("\n[ORCHESTRATOR] Starting LangGraph resume processing pipeline")
    
    initial_state = {
        "file_path": file_path,
        "raw_text": "",
        "structured_text": "",
        "resume_id": 0,
        "embedding": None,
        "status": "started",
        "error": None,
        "messages": []
    }
    
    # Execute workflow
    final_state = self.upload_workflow.invoke(initial_state)
    
    print(f"[ORCHESTRATOR] LangGraph pipeline complete")
    print(f"[ORCHESTRATOR] Status: {final_state['status']}")
    print(f"[ORCHESTRATOR] Messages: {final_state['messages']}")
    
    if final_state["status"] == "error":
        raise RuntimeError(final_state["error"])
    
    return {
        "id": final_state["resume_id"],
        "resume": final_state["structured_text"],
        "workflow_messages": final_state["messages"]
    }

def search_resumes_with_langgraph(self, query: str, top_k: int = None) -> Dict:
    """Search resumes using LangGraph workflow"""
    print("\n[ORCHESTRATOR] Starting LangGraph search pipeline")
    print(f"[ORCHESTRATOR] Query: {query}")
    
    initial_state = {
        "query": query,
        "top_k": top_k,
        "query_data": {},
        "query_type": "",
        "all_resumes": [],
        "filtered_ids": [],
        "search_results": [],
        "ranked_results": [],
        "final_results": {},
        "status": "started",
        "error": None,
        "messages": []
    }
    
    # Execute workflow
    final_state = self.search_workflow.invoke(initial_state)
    
    print(f"[ORCHESTRATOR] LangGraph search complete")
    print(f"[ORCHESTRATOR] Status: {final_state['status']}")
    print(f"[ORCHESTRATOR] Query Type: {final_state['query_type']}")
    print(f"[ORCHESTRATOR] Messages: {final_state['messages']}")
    
    if final_state["status"] == "error":
        raise RuntimeError(final_state["error"])
    
    # Add workflow metadata
    result = final_state["final_results"]
    result["workflow_metadata"] = {
        "messages": final_state["messages"],
        "query_type": final_state["query_type"]
    }
    
    return result

# ============================================================================
# UPDATE ORCHESTRATOR INITIALIZATION
# ============================================================================

# Modify the ResumeSystemOrchestrator.__init__ to include:
# At the end of __init__, add:
# self._add_langgraph_support()

# ============================================================================
# UPDATE FASTAPI ENDPOINTS
# ============================================================================

# Add new endpoints that use LangGraph:

@app.post("/upload_resume_langgraph/")
async def upload_resume_langgraph(file: UploadFile = File(...)):
    """Upload and process a resume PDF using LangGraph workflow"""
    temp_file_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(await file.read())
            temp_file_path = tmp.name
        
        result = orchestrator.process_resume_with_langgraph(temp_file_path)
        
        return JSONResponse(content=result)
    
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e)})
    
    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            os.remove(temp_file_path)

@app.post("/search_resume_langgraph/")
async def search_resume_langgraph(query: str = Query(...), top_k: int = None):
    """Search resumes using LangGraph workflow with comprehensive filtering"""
    try:
        result = orchestrator.search_resumes_with_langgraph(query, top_k)
        return JSONResponse(content=result)
    
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e)})

# ============================================================================
# USAGE INSTRUCTIONS
# ============================================================================
"""
INTEGRATION STEPS:

1. Add the imports at the top of your file
2. Add the LangGraph state classes (ResumeProcessingState, ResumeSearchState)
3. Add the LangGraphWorkflowBuilder class
4. Add the three new methods to ResumeSystemOrchestrator:
   - _add_langgraph_support()
   - process_resume_with_langgraph()
   - search_resumes_with_langgraph()
5. Call self._add_langgraph_support() at the end of __init__
6. Add the two new FastAPI endpoints

Your existing endpoints will continue to work as before.
New LangGraph endpoints:
- POST /upload_resume_langgraph/
- POST /search_resume_langgraph/

Benefits:
- Visual workflow representation
- Better error handling and recovery
- State checkpointing capability
- Easier debugging and monitoring
- Modular and maintainable agent orchestration
"""