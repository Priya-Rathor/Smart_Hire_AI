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
import pickle

load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY") or "AIzaSyCXf--84mjTCXxq_3QOQj2nvAaBnnnQs9Q"

class QueryType(Enum):
    FILTER = "filter"
    SEMANTIC = "semantic"
    SUMMARY = "summary"
    COMPARISON = "comparison"
    META = "meta"
    RANKING = "ranking"
    LIST_NAMES = "list_names"
    SUMMARY_ALL = "summary_all"
    SUMMARY_BY_CATEGORY = "summary_by_category"

@dataclass
class ResumeData:
    id: Optional[int] = None
    raw_text: str = ""
    structured_text: str = ""
    fields: Dict[str, str] = None
    embedding: Optional[np.ndarray] = None
    
    def __post_init__(self):
        if self.fields is None:
            self.fields = {}

class BaseAgent(ABC):
    def __init__(self, name: str):
        self.name = name
        self.logger_enabled = True
    
    def log(self, message: str):
        if self.logger_enabled:
            print(f"[{self.name}] {message}")
    
    @abstractmethod
    def execute(self, *args, **kwargs):
        pass

class PDFExtractionAgent(BaseAgent):
    def __init__(self):
        super().__init__("PDFExtractionAgent")
    
    def execute(self, file_path: str) -> str:
        self.log(f"Extracting text from: {file_path}")
        try:
            text = ""
            doc = fitz.open(file_path)
            for page_num, page in enumerate(doc):
                text += page.get_text("text")
            doc.close()
            self.log(f"Successfully extracted {len(text)} characters")
            return text.strip()
        except Exception as e:
            self.log(f"Error: {e}")
            raise RuntimeError(f"Failed to extract text from PDF: {e}")

class ResumeStructuringAgent(BaseAgent):
    def __init__(self, client: genai.Client):
        super().__init__("ResumeStructuringAgent")
        self.client = client
        self.prompt_template = """
You are an expert at summarizing resumes in plain text. 
Extract only the relevant information with short labels for each field.   
Include as much detail as possible from the resume.

Format like this:

ID: 
Name: 
Email: 
Phone: 
Location: 
DOB: 
Gender: 
Job Title: 
Experience (in years): 
Previous Companies: 
Last Education: 
Other Education: 
School Name: 
Certifications: 
Skills: 
Languages: 
Projects: 
Domain Expertise: 
Tools: 
Soft Skills: 

Resume:
{resume_text}
"""
    
    def execute(self, resume_text: str) -> str:
        self.log("Structuring resume with LLM")
        try:
            prompt = self.prompt_template.format(resume_text=resume_text)
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
            )
            structured = response.text
            self.log(f"Successfully structured resume ({len(structured)} chars)")
            return structured
        except Exception as e:
            self.log(f"Error: {e}")
            raise RuntimeError(f"Gemini API error: {e}")

class StorageAgent(BaseAgent):
    def __init__(self, csv_file: str = "resumes.csv"):
        super().__init__("StorageAgent")
        self.csv_file = csv_file
    
    def execute(self, resume_text: str) -> int:
        self.log("Saving resume to CSV")
        next_id = self._get_next_id()
        
        with open(self.csv_file, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["id", "resume"])
            if f.tell() == 0:
                writer.writeheader()
            writer.writerow({"id": next_id, "resume": resume_text})
        
        self.log(f"Saved resume with ID: {next_id}")
        return next_id
    
    def _get_next_id(self) -> int:
        if not os.path.exists(self.csv_file):
            return 1
        
        with open(self.csv_file, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            ids = [int(row["id"]) for row in reader if row.get("id")]
            return max(ids) + 1 if ids else 1
    
    def load_all_resumes(self) -> List[Dict]:
        self.log("Loading all resumes from CSV")
        resumes = []
        if os.path.exists(self.csv_file):
            with open(self.csv_file, "r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                resumes = [row for row in reader]
        self.log(f"Loaded {len(resumes)} resumes")
        return resumes

class EmbeddingAgent(BaseAgent):
    def __init__(self, model_name: str = 'all-MiniLM-L6-v2', embeddings_dir: str = "embeddings"):
        super().__init__("EmbeddingAgent")
        self.log(f"Loading embedding model: {model_name}")
        self.model = SentenceTransformer(model_name)
        self.embedding_dim = 384
        self.embeddings_dir = embeddings_dir
        
        # Create embeddings directory if it doesn't exist
        os.makedirs(self.embeddings_dir, exist_ok=True)
        self.log(f"Embeddings directory: {self.embeddings_dir}")
    
    def execute(self, text: str) -> np.ndarray:
        embedding = self.model.encode(text)
        return np.array(embedding, dtype='float32')
    
    def batch_execute(self, texts: List[str]) -> np.ndarray:
        self.log(f"Generating {len(texts)} embeddings")
        embeddings = self.model.encode(texts)
        return np.array(embeddings, dtype='float32')
    
    def save_embedding(self, embedding: np.ndarray, resume_id: int):
        """Save individual embedding to disk"""
        embedding_file = os.path.join(self.embeddings_dir, f"embedding_{resume_id}.pkl")
        with open(embedding_file, 'wb') as f:
            pickle.dump(embedding, f)
        self.log(f"Saved embedding for resume {resume_id}")
    
    def load_embedding(self, resume_id: int) -> Optional[np.ndarray]:
        """Load individual embedding from disk"""
        embedding_file = os.path.join(self.embeddings_dir, f"embedding_{resume_id}.pkl")
        if os.path.exists(embedding_file):
            with open(embedding_file, 'rb') as f:
                return pickle.load(f)
        return None
    
    def load_all_embeddings(self) -> Dict[int, np.ndarray]:
        """Load all embeddings from disk"""
        embeddings = {}
        if os.path.exists(self.embeddings_dir):
            for filename in os.listdir(self.embeddings_dir):
                if filename.startswith("embedding_") and filename.endswith(".pkl"):
                    resume_id = int(filename.replace("embedding_", "").replace(".pkl", ""))
                    embedding = self.load_embedding(resume_id)
                    if embedding is not None:
                        embeddings[resume_id] = embedding
        self.log(f"Loaded {len(embeddings)} embeddings from disk")
        return embeddings

class VectorStoreAgent(BaseAgent):
    def __init__(self, dimension: int = 384, index_file: str = "faiss_index.bin", mapping_file: str = "id_mapping.pkl"):
        super().__init__("VectorStoreAgent")
        self.dimension = dimension
        self.index_file = index_file
        self.mapping_file = mapping_file
        self.index = faiss.IndexFlatL2(dimension)
        self.resume_ids = []
        
        # Try to load existing index and mappings
        self.load_index()
    
    def execute(self, embedding: np.ndarray, resume_id: int):
        self.log(f"Adding embedding for resume ID: {resume_id}")
        self.index.add(np.array([embedding]))
        self.resume_ids.append(resume_id)
        
        # Auto-save after adding
        self.save_index()
    
    def search(self, query_embedding: np.ndarray, top_k: int = 5) -> List[tuple]:
        self.log(f"Searching for top {top_k} similar resumes")
        if self.index.ntotal == 0:
            raise RuntimeError("Vector store is empty. Upload resumes first.")
        
        distances, indices = self.index.search(np.array([query_embedding]), top_k)
        results = []
        for idx, dist in zip(indices[0], distances[0]):
            results.append((self.resume_ids[idx], float(dist)))
        
        self.log(f"Found {len(results)} results")
        return results
    
    def save_index(self):
        """Save FAISS index and ID mappings to disk"""
        try:
            # Save FAISS index
            faiss.write_index(self.index, self.index_file)
            
            # Save ID mappings
            with open(self.mapping_file, 'wb') as f:
                pickle.dump(self.resume_ids, f)
            
            self.log(f"Saved index with {self.index.ntotal} vectors to {self.index_file}")
        except Exception as e:
            self.log(f"Error saving index: {e}")
    
    def load_index(self):
        """Load FAISS index and ID mappings from disk"""
        try:
            if os.path.exists(self.index_file) and os.path.exists(self.mapping_file):
                # Load FAISS index
                self.index = faiss.read_index(self.index_file)
                
                # Load ID mappings
                with open(self.mapping_file, 'rb') as f:
                    self.resume_ids = pickle.load(f)
                
                self.log(f"Loaded index with {self.index.ntotal} vectors from {self.index_file}")
            else:
                self.log("No existing index found. Starting fresh.")
        except Exception as e:
            self.log(f"Error loading index: {e}. Starting with empty index.")
            self.index = faiss.IndexFlatL2(self.dimension)
            self.resume_ids = []
    
    def rebuild_index(self, embeddings_dict: Dict[int, np.ndarray]):
        """Rebuild the entire index from a dictionary of embeddings"""
        self.log(f"Rebuilding index with {len(embeddings_dict)} embeddings")
        
        # Create new index
        self.index = faiss.IndexFlatL2(self.dimension)
        self.resume_ids = []
        
        # Sort by ID to maintain consistency
        sorted_ids = sorted(embeddings_dict.keys())
        
        for resume_id in sorted_ids:
            embedding = embeddings_dict[resume_id]
            self.index.add(np.array([embedding]))
            self.resume_ids.append(resume_id)
        
        # Save the rebuilt index
        self.save_index()
        self.log(f"Index rebuilt with {self.index.ntotal} vectors")

class UniversalQueryAgent(BaseAgent):
    """Enhanced query understanding agent with improved skill and institution detection"""
    
    def __init__(self, client: genai.Client):
        super().__init__("UniversalQueryAgent")
        self.client = client
    
    def execute(self, query: str) -> Dict:
        self.log(f"Analyzing query: {query}")
        
        prompt = f"""
You are an advanced AI query parser for a resume search system. Analyze the user's query and extract ALL relevant information.

**Query Types:**
1. FILTER: Specific criteria-based search (skills, experience, education, location, etc.)
2. SEMANTIC: Natural language description or vague requirements
3. SUMMARY: Asking for resume summary or insights
4. COMPARISON: Comparing two or more candidates
5. META: Database statistics or overview questions
6. RANKING: Asking for top/best matches
7. LIST_NAMES: Asking to list all candidate names
8. SUMMARY_ALL: Asking for summary of all resumes
9. SUMMARY_BY_CATEGORY: Asking to summarize candidates by categories

**Your Task:**
Analyze the query and return a JSON with:
- query_type: one of [filter, semantic, summary, comparison, meta, ranking, list_names, summary_all, summary_by_category]
- filter_criteria: (if applicable) object with any of:
  - experience_min: number or null
  - experience_max: number or null
  - experience_exact: number or null
  - skills: array of required skills
  - skill_operator: "AND" or "OR"
  - education: degree name(s)
  - location: location string or array
  - job_title: role/position name
  - company: company name(s)
  - certifications: certification names
  - projects: project keywords
  - tools: software/tool names
  - cgpa_min: minimum CGPA
  - institution: college/university name or array
  - graduation_year: year of graduation
  - batch_year: same as graduation_year
  - soft_skills: soft skill keywords
  - gender: "male" or "female" (if specified)
  - domain: domain expertise keywords
- semantic_query: (if semantic) the natural language query
- summary_target: (if summary) candidate name or "all"
- comparison_targets: (if comparison) array of candidate names
- meta_query: (if meta) what statistics are requested
- category_type: (if summary_by_category) "experience", "location", "skills", "education", "institution"
- top_k: how many results - ONLY set this if query explicitly mentions a number (e.g., "top 3", "best 5"). Otherwise DO NOT include top_k field at all.

**CRITICAL TOP_K RULES:**
- ONLY include top_k if the query explicitly mentions: "top X", "best X", "first X", "X candidates", "X profiles", "X resumes"
- "Show candidates" → NO top_k (return all)
- "Find engineers" → NO top_k (return all)
- "List profiles" → NO top_k (return all)
- "Top 5 candidates" → top_k: 5
- "Best 3 profiles" → top_k: 3
- "First 10 resumes" → top_k: 10
- If no number is mentioned, DO NOT include top_k in the response

**CRITICAL RULES:**

**1. SKILL DETECTION (ALWAYS FILTER):**
- Any query mentioning specific technologies/tools → FILTER query
- "Who knows X" → filter with skills: ["X"]
- "candidates with X and Y" → filter with skills: ["X", "Y"], skill_operator: "AND"
- "X or Y" → filter with skills: ["X", "Y"], skill_operator: "OR"
- "X + Y" → filter with skills: ["X", "Y"], skill_operator: "AND"
- Plus sign always means AND
- Common tech skills: Python, Java, JavaScript, React, Angular, AWS, FPGA, Verilog, SystemVerilog, RTL, VLSI, Machine Learning, AI, DevOps, Kafka, Microservices, etc.

**2. EXPERIENCE LEVELS:**
- "senior-level" or "senior" → experience_min: 5
- "mid-level" → experience_min: 3, experience_max: 7
- "junior" or "entry-level" → experience_min: 0, experience_max: 3
- "freshers" or "fresher" → experience_exact: 0
- "X+ years" or "X plus years" → experience_min: X
- "X-Y years" → experience_min: X, experience_max: Y
- "less than X" → experience_max: X
- "X years" (exact) → experience_exact: X

**3. INSTITUTION MATCHING:**
- "IIT" matches: IIT, I.I.T, Indian Institute of Technology, IIT Delhi, IIT Bombay, etc.
- "NIT" matches: NIT, National Institute of Technology, NIT Trichy, NIT Warangal, etc.
- "BITS" matches: BITS, BITS Pilani, Birla Institute of Technology
- "IIIT" matches: IIIT, IIIT Hyderabad, IIIT Bangalore, etc.
- "IIT or NIT" → institution: ["IIT", "NIT"]
- "IIT, NIT or BITS" → institution: ["IIT", "NIT", "BITS"]
- "from IIT Delhi" → institution: "IIT Delhi"
- "tier 1 colleges" → institution: "TIER1"
- "premier institutions" → institution: "PREMIER"
- "other colleges" → institution: "OTHER"

Now analyze this query:
{query}

REMEMBER: If the query mentions ANY specific technology, tool, or skill name, it MUST be a filter query!
"""

        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            
            text = response.text.strip()
            json_match = re.search(r'\{.*\}', text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                self.log(f"Parsed query type: {result.get('query_type')}")
                self.log(f"Filter criteria: {result.get('filter_criteria')}")
                return result
            else:
                self.log("Could not parse JSON, defaulting to semantic")
                return {"query_type": "semantic", "semantic_query": query, "top_k": 5}
        except Exception as e:
            self.log(f"Error: {e}. Defaulting to semantic search")
            traceback.print_exc()
            return {"query_type": "semantic", "semantic_query": query, "top_k": 5}

class AdvancedFilterAgent(BaseAgent):
    """Enhanced filter agent with comprehensive multi-criteria filtering"""
    
    def __init__(self):
        super().__init__("AdvancedFilterAgent")
    
    def execute(self, resumes: List[Dict], criteria: Dict) -> List[int]:
        self.log(f"Filtering {len(resumes)} resumes with criteria: {criteria}")
        
        filtered_ids = []
        
        for resume in resumes:
            try:
                resume_id = int(resume["id"])
                resume_text = resume["resume"]
                
                fields = self._parse_fields(resume_text)
                
                if self._matches_all_criteria(fields, resume_text, criteria):
                    filtered_ids.append(resume_id)
                
            except Exception as e:
                self.log(f"Error processing resume {resume.get('id')}: {e}")
                continue
        
        self.log(f"Filtered to {len(filtered_ids)} resumes")
        return filtered_ids
    
    def _parse_fields(self, resume_text: str) -> Dict[str, str]:
        fields = {}
        for line in resume_text.split("\n"):
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip()] = value.strip()
        return fields
    
    def _matches_all_criteria(self, fields: Dict[str, str], full_text: str, criteria: Dict) -> bool:
        """Check if resume matches ALL criteria"""
        
        if not self._check_experience(fields, criteria):
            return False
        
        if not self._check_education(fields, criteria):
            return False
        
        if not self._check_skills(fields, full_text, criteria):
            return False
        
        if not self._check_location(fields, criteria):
            return False
        
        if not self._check_job_title(fields, criteria):
            return False
        
        if not self._check_institution(fields, criteria):
            return False
        
        if not self._check_company(fields, full_text, criteria):
            return False
        
        if not self._check_projects(fields, full_text, criteria):
            return False
        
        if not self._check_tools(fields, full_text, criteria):
            return False
        
        if not self._check_certifications(fields, full_text, criteria):
            return False
        
        if not self._check_cgpa(fields, criteria):
            return False
        
        if not self._check_soft_skills(fields, full_text, criteria):
            return False
        
        if not self._check_graduation_year(fields, criteria):
            return False
        
        if not self._check_gender(fields, criteria):
            return False
        
        if not self._check_domain(fields, full_text, criteria):
            return False
        
        return True
    
    def _check_experience(self, fields: Dict, criteria: Dict) -> bool:
        exp_str = fields.get("Experience (in years)", "")
        exp_years = self._extract_years(exp_str)
        
        if criteria.get("experience_exact") is not None:
            if exp_years is None or exp_years != float(criteria["experience_exact"]):
                return False
        
        if criteria.get("experience_min") is not None:
            if exp_years is None or exp_years < float(criteria["experience_min"]):
                return False
        
        if criteria.get("experience_max") is not None:
            if exp_years is None or exp_years > float(criteria["experience_max"]):
                return False
        
        return True
    
    def _check_education(self, fields: Dict, criteria: Dict) -> bool:
        if not criteria.get("education"):
            return True
        
        education_field = (
            fields.get("Last Education", "").lower()
            + " "
            + fields.get("Other Education", "").lower()
        ).strip()
        
        edu_query = criteria["education"].strip()
        
        if edu_query == "ANY":
            return bool(education_field)
        elif edu_query == "MASTERS":
            masters_keywords = ["mtech", "m.tech", "mba", "msc", "m.sc", "master", "m tech", "m sc"]
            return any(kw in education_field for kw in masters_keywords)
        elif edu_query == "ENGINEERING":
            eng_keywords = ["btech", "b.tech", "b.e", "mtech", "m.tech", "engineering", "b tech", "m tech"]
            return any(kw in education_field for kw in eng_keywords)
        elif " OR " in edu_query:
            degrees = [d.strip().lower() for d in edu_query.split(" OR ")]
            return any(self._match_degree(deg, education_field) for deg in degrees)
        else:
            return self._match_degree(edu_query.lower(), education_field)
    
    def _match_degree(self, degree: str, education_text: str) -> bool:
        degree_synonyms = {
            "b.tech": ["btech", "b.tech", "b tech", "bachelor of technology"],
            "b.e": ["b.e", "be", "b e", "bachelor of engineering"],
            "m.tech": ["mtech", "m.tech", "m tech", "master of technology"],
            "mba": ["mba", "master of business administration", "m.b.a"],
            "msc": ["msc", "m.sc", "m sc", "master of science"],
            "bsc": ["bsc", "b.sc", "b sc", "bachelor of science"],
            "phd": ["phd", "ph.d", "doctor of philosophy", "doctorate"],
        }
        
        degree_clean = degree.replace(".", "").replace(" ", "")
        synonyms = degree_synonyms.get(degree, [degree, degree_clean])
        
        return any(syn in education_text for syn in synonyms)
    
    def _check_skills(self, fields: Dict, full_text: str, criteria: Dict) -> bool:
        if not criteria.get("skills") or len(criteria["skills"]) == 0:
            return True
        
        search_text = " ".join([
            fields.get("Skills", ""),
            fields.get("Job Title", ""),
            fields.get("Projects", ""),
            fields.get("Tools", ""),
            fields.get("Domain Expertise", ""),
            full_text
        ]).lower()
        
        skill_operator = criteria.get("skill_operator", "AND")
        
        def skill_matches(skill: str, text: str) -> bool:
            skill_lower = skill.lower().strip()
            
            skill_variations = {
                "java": ["java", "java8", "java 8", "java11", "core java"],
                "python": ["python", "python3", "python 3"],
                "javascript": ["javascript", "js", "java script"],
                "react": ["react", "reactjs", "react.js"],
                "angular": ["angular", "angularjs"],
                "machine learning": ["ml", "machine learning", "machinelearning"],
                "deep learning": ["dl", "deep learning"],
                "fpga": ["fpga", "fpga design", "field programmable"],
                "rtl": ["rtl", "rtl design", "register transfer"],
                "verilog": ["verilog", "system verilog", "systemverilog"],
                "systemverilog": ["systemverilog", "system verilog"],
                "vlsi": ["vlsi", "vlsi design"],
                "pcb": ["pcb", "pcb design", "printed circuit"],
                "aws": ["aws", "amazon web services"],
                "azure": ["azure", "microsoft azure", "azure cloud"],
                "spring boot": ["spring boot", "springboot"],
                "mongodb": ["mongodb", "mongo db", "mongo"],
                "kafka": ["kafka", "apache kafka"],
                "spark": ["spark", "apache spark"],
                "microservices": ["microservices", "micro services", "microservice"],
                "vivado": ["vivado", "xilinx vivado"],
                "modelsim": ["modelsim", "mentor modelsim", "questasim"],
                "questasim": ["questasim", "questa sim", "modelsim"],
                "ise": ["ise", "xilinx ise"],
                "axi": ["axi", "axi protocol", "axi bus"],
                "neural network": ["neural network", "neural networks", "nn"],
                "sales": ["sales", "selling", "business development"],
                "marketing": ["marketing", "market"],
                "backend": ["backend", "back-end", "back end"],
                "frontend": ["frontend", "front-end", "front end"],
                "generative ai": ["generative ai", "gen ai", "genai", "generative artificial intelligence"],
                "langchain": ["langchain", "lang chain"],
                "rag": ["rag", "retrieval augmented generation"],
                "chatbot": ["chatbot", "chat bot", "conversational ai"],
                "cloud": ["cloud", "cloud computing"],
                "docker": ["docker", "containerization"],
                "node.js": ["nodejs", "node.js", "node js"],
                "postgresql": ["postgresql", "postgres", "psql"],
                "typescript": ["typescript", "ts"],
                "it hardware": ["it hardware", "hardware", "computer hardware"],
                "automation": ["automation", "automated", "automate"],
                "recommendation": ["recommendation", "recommender", "recommendations"],
            }
            
            if skill_lower in text:
                return True
            
            variations_to_check = skill_variations.get(skill_lower, [skill_lower])
            
            for variation in variations_to_check:
                if variation in text:
                    return True
            
            pattern = r'\b' + re.escape(skill_lower) + r'\b'
            if re.search(pattern, text, re.IGNORECASE):
                return True
            
            return False
        
        if skill_operator == "AND":
            return all(skill_matches(skill, search_text) for skill in criteria["skills"])
        elif skill_operator == "OR":
            return any(skill_matches(skill, search_text) for skill in criteria["skills"])
        else:
            return True
    
    def _check_location(self, fields: Dict, criteria: Dict) -> bool:
        if not criteria.get("location"):
            return True
        
        location_str = fields.get("Location", "").lower()
        
        if isinstance(criteria["location"], list):
            return any(loc.lower() in location_str for loc in criteria["location"])
        else:
            return criteria["location"].lower() in location_str
    
    def _check_job_title(self, fields: Dict, criteria: Dict) -> bool:
        if not criteria.get("job_title"):
            return True
        
        job_title_str = (
            fields.get("Job Title", "") + " " + 
            fields.get("Previous Companies", "")
        ).lower()
        
        required_title = criteria["job_title"].lower().strip()
        
        if required_title in job_title_str:
            return True
        
        title_variations = {
            "engineer": ["engineer", "engineering", "engg"],
            "developer": ["developer", "development", "dev"],
            "designer": ["designer", "design"],
            "architect": ["architect", "architecture"],
            "manager": ["manager", "management", "mgr"],
            "analyst": ["analyst", "analysis"],
            "scientist": ["scientist", "science"],
            "lead": ["lead", "tech lead", "technical lead", "team lead"],
            "head": ["head", "head of", "department head"],
            "verification": ["verification", "verify", "validator"],
        }
        
        variations = title_variations.get(required_title, [required_title])
        return any(var in job_title_str for var in variations)
    
    def _check_institution(self, fields: Dict, criteria: Dict) -> bool:
        if not criteria.get("institution"):
            return True
        
        school_str = (
            fields.get("School Name", "") + " " +
            fields.get("Last Education", "") + " " +
            fields.get("Other Education", "")
        ).lower()
        
        institution_query = criteria["institution"]
        
        if isinstance(institution_query, list):
            return any(self._match_institution(inst, school_str) for inst in institution_query)
        else:
            return self._match_institution(institution_query, school_str)
    
    def _match_institution(self, institution: str, school_text: str) -> bool:
        """Enhanced institution matching with comprehensive patterns"""
        institution_lower = institution.lower().strip()
        
        if institution_lower == "tier1" or institution_lower == "premier":
            tier1_keywords = [
                "iit", "indian institute of technology",
                "nit", "national institute of technology",
                "bits", "birla institute of technology",
                "iiit", "indian institute of information technology",
                "iisc", "indian institute of science",
                "dtu", "delhi technological university",
                "nsit", "ict"
            ]
            return any(kw in school_text for kw in tier1_keywords)
        
        if institution_lower == "top_engineering":
            eng_keywords = [
                "iit", "nit", "bits", "iiit", "iisc", "dtu", "nsit",
                "engineering college", "institute of technology"
            ]
            return any(kw in school_text for kw in eng_keywords)
        
        if institution_lower == "other":
            tier1_keywords = ["iit", "nit", "bits", "iiit", "iisc", "dtu", "nsit"]
            has_education = bool(school_text.strip())
            is_tier1 = any(kw in school_text for kw in tier1_keywords)
            return has_education and not is_tier1
        
        if institution_lower == "iit":
            iit_variants = [
                "iit", "i.i.t", "i i t", "indian institute of technology",
                "iit delhi", "iit bombay", "iit madras", "iit kanpur",
                "iit kharagpur", "iit roorkee", "iit guwahati",
                "iit hyderabad", "iit indore", "iit bhubaneswar"
            ]
            return any(variant in school_text for variant in iit_variants)
        
        if institution_lower == "nit":
            nit_variants = [
                "nit", "n.i.t", "national institute of technology",
                "nit trichy", "nit warangal", "nit surathkal",
                "nit rourkela", "nit calicut", "nit durgapur"
            ]
            return any(variant in school_text for variant in nit_variants)
        
        if institution_lower == "bits":
            bits_variants = [
                "bits", "b.i.t.s", "birla institute of technology",
                "bits pilani", "bits goa", "bits hyderabad"
            ]
            return any(variant in school_text for variant in bits_variants)
        
        if institution_lower == "iiit":
            iiit_variants = [
                "iiit", "i.i.i.t", "iiit hyderabad", "iiit bangalore",
                "iiit delhi", "iiit allahabad",
                "indian institute of information technology"
            ]
            return any(variant in school_text for variant in iiit_variants)
        
        institution_normalized = institution_lower.replace(".", "").replace("-", " ")
        text_normalized = school_text.replace(".", "").replace("-", " ")
        
        if institution_normalized in text_normalized:
            return True
        
        if len(institution_lower) <= 10:
            pattern = r'\b' + re.escape(institution_lower) + r'\b'
            if re.search(pattern, school_text, re.IGNORECASE):
                return True
        
        return False
    
    def _check_company(self, fields: Dict, full_text: str, criteria: Dict) -> bool:
        if not criteria.get("company"):
            return True
        
        company_str = (
            fields.get("Previous Companies", "") + " " + 
            fields.get("School Name", "") + " " +
            full_text
        ).lower()
        
        required_company = criteria["company"].lower()
        
        company_keywords = {
            "microsoft": ["microsoft", "msft"],
            "maven silicon": ["maven silicon", "maven", "mavensilicon"],
            "startup": ["startup", "start-up", "start up"],
            "product": ["product company", "product-based", "product based"],
        }
        
        keywords = company_keywords.get(required_company, [required_company])
        
        if isinstance(criteria["company"], list):
            return any(comp.lower() in company_str for comp in criteria["company"])
        else:
            return any(kw in company_str for kw in keywords)
    
    def _check_projects(self, fields: Dict, full_text: str, criteria: Dict) -> bool:
        if not criteria.get("projects"):
            return True
        
        projects_str = (
            fields.get("Projects", "") + " " + 
            fields.get("Skills", "") + " " +
            full_text
        ).lower()
        
        project_variations = {
            "rag": ["rag", "retrieval augmented generation", "retrieval-augmented"],
            "chatbot": ["chatbot", "chat bot", "conversational ai", "chat application"],
            "langchain": ["langchain", "lang chain"],
            "recommendation": ["recommendation system", "recommender system", "recommendation engine"],
        }
        
        if isinstance(criteria["projects"], list):
            operator = criteria.get("skill_operator", "AND")
            
            def project_matches(project: str) -> bool:
                project_lower = project.lower()
                variations = project_variations.get(project_lower, [project_lower])
                return any(var in projects_str for var in variations)
            
            if operator == "AND":
                return all(project_matches(proj) for proj in criteria["projects"])
            else:
                return any(project_matches(proj) for proj in criteria["projects"])
        else:
            required_project = criteria["projects"].lower()
            variations = project_variations.get(required_project, [required_project])
            return any(var in projects_str for var in variations)
    
    def _check_tools(self, fields: Dict, full_text: str, criteria: Dict) -> bool:
        if not criteria.get("tools"):
            return True
        
        tools_str = (fields.get("Skills", "") + " " + fields.get("Tools", "") + " " + full_text).lower()
        
        if isinstance(criteria["tools"], list):
            return any(tool.lower() in tools_str for tool in criteria["tools"])
        else:
            return criteria["tools"].lower() in tools_str
    
    def _check_certifications(self, fields: Dict, full_text: str, criteria: Dict) -> bool:
        if not criteria.get("certifications"):
            return True
        
        cert_str = (
            fields.get("Certifications", "") + " " + 
            fields.get("Skills", "") + " " +
            full_text
        ).lower()
        
        cert_variations = {
            "azure": ["azure", "microsoft azure", "azure certification", "az-"],
            "aws": ["aws", "amazon web services", "aws certified"],
            "google cloud": ["gcp", "google cloud", "google cloud platform"],
        }
        
        required_cert = criteria["certifications"].lower() if isinstance(criteria["certifications"], str) else criteria["certifications"][0].lower()
        
        variations = cert_variations.get(required_cert, [required_cert])
        
        if isinstance(criteria["certifications"], list):
            return any(any(var in cert_str for var in cert_variations.get(cert.lower(), [cert.lower()])) for cert in criteria["certifications"])
        else:
            return any(var in cert_str for var in variations)
    
    def _check_cgpa(self, fields: Dict, criteria: Dict) -> bool:
        if criteria.get("cgpa_min") is None:
            return True
        
        education_text = fields.get("Last Education", "") + " " + fields.get("Other Education", "")
        cgpa_match = re.search(r'(\d+\.?\d*)\s*(cgpa|gpa)', education_text.lower())
        
        if cgpa_match:
            cgpa = float(cgpa_match.group(1))
            return cgpa >= float(criteria["cgpa_min"])
        
        return False
    
    def _check_soft_skills(self, fields: Dict, full_text: str, criteria: Dict) -> bool:
        if not criteria.get("soft_skills"):
            return True
        
        soft_skills_str = fields.get("Soft Skills", "").lower() + " " + full_text.lower()
        
        if isinstance(criteria["soft_skills"], list):
            return any(skill.lower() in soft_skills_str for skill in criteria["soft_skills"])
        else:
            return criteria["soft_skills"].lower() in soft_skills_str
    
    def _check_graduation_year(self, fields: Dict, criteria: Dict) -> bool:
        if not criteria.get("graduation_year") and not criteria.get("batch_year"):
            return True
        
        target_year = criteria.get("graduation_year") or criteria.get("batch_year")
        
        education_text = (
            fields.get("Last Education", "") + " " + 
            fields.get("Other Education", "") + " " +
            fields.get("DOB", "")
        )
        
        year_pattern = r'\b(20\d{2})\b'
        found_years = re.findall(year_pattern, education_text)
        
        if found_years:
            found_years_int = [int(year) for year in found_years]
            max_year = max(found_years_int)
            
            if int(target_year) == max_year or int(target_year) in found_years_int:
                return True
        
        return False
    
    def _check_gender(self, fields: Dict, criteria: Dict) -> bool:
        if not criteria.get("gender"):
            return True
        
        gender_field = fields.get("Gender", "").lower().strip()
        required_gender = criteria["gender"].lower().strip()
        
        gender_synonyms = {
            "male": ["male", "m", "man"],
            "female": ["female", "f", "woman"],
        }
        
        synonyms = gender_synonyms.get(required_gender, [required_gender])
        return any(syn in gender_field for syn in synonyms)
    
    def _check_domain(self, fields: Dict, full_text: str, criteria: Dict) -> bool:
        if not criteria.get("domain"):
            return True
        
        domain_str = (
            fields.get("Domain Expertise", "") + " " +
            fields.get("Projects", "") + " " +
            fields.get("Skills", "") + " " +
            full_text
        ).lower()
        
        if isinstance(criteria["domain"], list):
            return any(dom.lower() in domain_str for dom in criteria["domain"])
        else:
            return criteria["domain"].lower() in domain_str
    
    def _extract_years(self, exp_str: str) -> Optional[float]:
        if not exp_str:
            return None
        
        exp_str = exp_str.lower().strip()
        
        if "fresher" in exp_str or exp_str == "0":
            return 0.0
        
        match = re.search(r'(\d+(?:\.\d+)?)', exp_str)
        if match:
            return float(match.group(1))
        
        return None

class LLMAgent(BaseAgent):
    """Agent for handling summary, comparison, meta, and special queries using LLM"""
    
    def __init__(self, client: genai.Client):
        super().__init__("LLMAgent")
        self.client = client
    
    def execute(self, query_type: str, resumes: List[Dict], query_data: Dict, query: str) -> Dict:
        self.log(f"Handling {query_type} query")
        
        if query_type == "summary":
            return self._handle_summary(resumes, query_data, query)
        elif query_type == "comparison":
            return self._handle_comparison(resumes, query_data, query)
        elif query_type == "meta":
            return self._handle_meta(resumes, query_data, query)
        elif query_type == "list_names":
            return self._handle_list_names(resumes)
        elif query_type == "summary_all":
            return self._handle_summary_all(resumes, query)
        elif query_type == "summary_by_category":
            return self._handle_summary_by_category(resumes, query_data, query)
        else:
            return {"error": f"Unsupported query type: {query_type}"}
    
    def _handle_list_names(self, resumes: List[Dict]) -> Dict:
        self.log("Listing all candidate names")
        
        candidates = []
        for resume in resumes:
            try:
                fields = {}
                for line in resume["resume"].split("\n"):
                    if ":" in line:
                        key, value = line.split(":", 1)
                        fields[key.strip()] = value.strip()
                
                name = fields.get("Name", "").strip()
                if name:
                    candidates.append({
                        "id": int(resume["id"]),
                        "name": name,
                        "email": fields.get("Email", ""),
                        "phone": fields.get("Phone", ""),
                        "job_title": fields.get("Job Title", ""),
                        "experience": fields.get("Experience (in years)", ""),
                        "location": fields.get("Location", "")
                    })
            except Exception as e:
                self.log(f"Error parsing resume {resume.get('id')}: {e}")
                continue
        
        return {
            "query_type": "list_names",
            "total_candidates": len(candidates),
            "candidates": candidates
        }
    
    def _handle_summary_all(self, resumes: List[Dict], query: str) -> Dict:
        self.log("Generating summary for all resumes")
        
        if not resumes:
            return {
                "query_type": "summary_all",
                "summary": "No resumes found in the database."
            }
        
        all_fields = []
        for resume in resumes:
            fields = {}
            for line in resume["resume"].split("\n"):
                if ":" in line:
                    key, value = line.split(":", 1)
                    fields[key.strip()] = value.strip()
            all_fields.append(fields)
        
        summary_data = {
            "total_resumes": len(resumes),
            "sample_resumes": [resume["resume"][:800] for resume in resumes[:5]]
        }
        
        prompt = f"""
Based on the resume database, provide a comprehensive summary addressing: "{query}"

Database Statistics:
- Total Resumes: {summary_data['total_resumes']}

Sample Resumes (first 5):
{chr(10).join(['---' + chr(10) + resume for resume in summary_data['sample_resumes']])}

Provide a detailed summary covering:
1. Total number of candidates
2. Common job titles/roles
3. Average experience levels
4. Key skills represented
5. Educational backgrounds
6. Geographic distribution (if available)
7. Notable patterns or insights

Format the summary in clear sections.
"""
        
        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            
            return {
                "query_type": "summary_all",
                "total_resumes": len(resumes),
                "summary": response.text.strip()
            }
        except Exception as e:
            self.log(f"Error generating summary: {e}")
            return {"query_type": "summary_all", "error": str(e)}
    
    def _handle_summary_by_category(self, resumes: List[Dict], query_data: Dict, query: str) -> Dict:
        self.log("Generating category-based summary")
        
        category_type = query_data.get("category_type", "experience")
        
        if not resumes:
            return {
                "query_type": "summary_by_category",
                "category_type": category_type,
                "summary": "No resumes found in the database."
            }
        
        all_fields = []
        for resume in resumes:
            fields = {}
            for line in resume["resume"].split("\n"):
                if ":" in line:
                    key, value = line.split(":", 1)
                    fields[key.strip()] = value.strip()
            all_fields.append(fields)
        
        if category_type == "experience":
            categories = self._categorize_by_experience(all_fields)
        elif category_type == "location":
            categories = self._categorize_by_location(all_fields)
        elif category_type == "skills":
            categories = self._categorize_by_skills(all_fields)
        elif category_type == "education":
            categories = self._categorize_by_education(all_fields)
        elif category_type == "institution":
            categories = self._categorize_by_institution(all_fields)
        else:
            categories = {"Unknown": len(all_fields)}
        
        prompt = f"""
Based on the resume database, provide a summary categorized by {category_type}.

Query: "{query}"

Categorization Results:
{json.dumps(categories, indent=2)}

Total Resumes: {len(resumes)}

Provide a clear, structured summary explaining:
1. Distribution across categories
2. Key insights for each category
3. Notable patterns or trends
4. Recommendations if applicable

Format with clear sections and bullet points.
"""
        
        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            
            return {
                "query_type": "summary_by_category",
                "category_type": category_type,
                "categories": categories,
                "total_resumes": len(resumes),
                "summary": response.text.strip()
            }
        except Exception as e:
            self.log(f"Error generating category summary: {e}")
            return {
                "query_type": "summary_by_category",
                "category_type": category_type,
                "categories": categories,
                "error": str(e)
            }
    
    def _categorize_by_experience(self, all_fields: List[Dict]) -> Dict:
        categories = {
            "Freshers (0 years)": [],
            "Junior (0-3 years)": [],
            "Mid-level (3-7 years)": [],
            "Senior (7+ years)": []
        }
        
        for fields in all_fields:
            exp_str = fields.get("Experience (in years)", "")
            name = fields.get("Name", "Unknown")
            
            match = re.search(r'(\d+(?:\.\d+)?)', exp_str)
            if match:
                exp_years = float(match.group(1))
            elif "fresher" in exp_str.lower():
                exp_years = 0
            else:
                continue
            
            if exp_years == 0:
                categories["Freshers (0 years)"].append(name)
            elif exp_years <= 3:
                categories["Junior (0-3 years)"].append(name)
            elif exp_years <= 7:
                categories["Mid-level (3-7 years)"].append(name)
            else:
                categories["Senior (7+ years)"].append(name)
        
        result = {}
        for category, names in categories.items():
            result[category] = {
                "count": len(names),
                "candidates": names[:10]
            }
        
        return result
    
    def _categorize_by_location(self, all_fields: List[Dict]) -> Dict:
        location_map = {}
        
        for fields in all_fields:
            location = fields.get("Location", "Unknown").strip()
            name = fields.get("Name", "Unknown")
            
            if not location or location == "Unknown":
                location = "Not Specified"
            
            if location not in location_map:
                location_map[location] = []
            location_map[location].append(name)
        
        result = {}
        for location, names in location_map.items():
            result[location] = {
                "count": len(names),
                "candidates": names[:10]
            }
        
        return result
    
    def _categorize_by_skills(self, all_fields: List[Dict]) -> Dict:
        skill_categories = {
            "Python": [],
            "Java": [],
            "JavaScript/React": [],
            "FPGA/VLSI": [],
            "Machine Learning/AI": [],
            "DevOps/Cloud": [],
            "Data Engineering": [],
            "Other": []
        }
        
        for fields in all_fields:
            skills_str = fields.get("Skills", "").lower()
            name = fields.get("Name", "Unknown")
            
            categorized = False
            
            if "python" in skills_str:
                skill_categories["Python"].append(name)
                categorized = True
            if "java" in skills_str and "javascript" not in skills_str:
                skill_categories["Java"].append(name)
                categorized = True
            if "javascript" in skills_str or "react" in skills_str:
                skill_categories["JavaScript/React"].append(name)
                categorized = True
            if "fpga" in skills_str or "vlsi" in skills_str:
                skill_categories["FPGA/VLSI"].append(name)
                categorized = True
            if "machine learning" in skills_str or "ml" in skills_str or "ai" in skills_str:
                skill_categories["Machine Learning/AI"].append(name)
                categorized = True
            if "devops" in skills_str or "aws" in skills_str or "cloud" in skills_str:
                skill_categories["DevOps/Cloud"].append(name)
                categorized = True
            if "data engineering" in skills_str or "kafka" in skills_str or "spark" in skills_str:
                skill_categories["Data Engineering"].append(name)
                categorized = True
            
            if not categorized:
                skill_categories["Other"].append(name)
        
        result = {}
        for skill, names in skill_categories.items():
            if len(names) > 0:
                result[skill] = {
                    "count": len(names),
                    "candidates": names[:10]
                }
        
        return result
    
    def _categorize_by_education(self, all_fields: List[Dict]) -> Dict:
        edu_categories = {
            "B.Tech/B.E": [],
            "M.Tech/M.E": [],
            "MBA": [],
            "B.Sc/M.Sc": [],
            "PhD": [],
            "Other": []
        }
        
        for fields in all_fields:
            edu_str = fields.get("Last Education", "").lower() + " " + fields.get("Other Education", "").lower()
            name = fields.get("Name", "Unknown")
            
            if "b.tech" in edu_str or "btech" in edu_str or "b.e" in edu_str:
                edu_categories["B.Tech/B.E"].append(name)
            elif "m.tech" in edu_str or "mtech" in edu_str or "m.e" in edu_str:
                edu_categories["M.Tech/M.E"].append(name)
            elif "mba" in edu_str:
                edu_categories["MBA"].append(name)
            elif "b.sc" in edu_str or "m.sc" in edu_str or "bsc" in edu_str or "msc" in edu_str:
                edu_categories["B.Sc/M.Sc"].append(name)
            elif "phd" in edu_str or "ph.d" in edu_str:
                edu_categories["PhD"].append(name)
            else:
                edu_categories["Other"].append(name)
        
        result = {}
        for edu, names in edu_categories.items():
            if len(names) > 0:
                result[edu] = {
                    "count": len(names),
                    "candidates": names[:10]
                }
        
        return result
    
    def _categorize_by_institution(self, all_fields: List[Dict]) -> Dict:
        inst_categories = {
            "IIT": [],
            "NIT": [],
            "BITS": [],
            "IIIT": [],
            "Other Premier": [],
            "Other": []
        }
        
        for fields in all_fields:
            school_str = fields.get("School Name", "").lower()
            name = fields.get("Name", "Unknown")
            
            if "iit" in school_str:
                inst_categories["IIT"].append(name)
            elif "nit" in school_str:
                inst_categories["NIT"].append(name)
            elif "bits" in school_str:
                inst_categories["BITS"].append(name)
            elif "iiit" in school_str:
                inst_categories["IIIT"].append(name)
            elif "iisc" in school_str or "dtu" in school_str:
                inst_categories["Other Premier"].append(name)
            else:
                inst_categories["Other"].append(name)
        
        result = {}
        for inst, names in inst_categories.items():
            if len(names) > 0:
                result[inst] = {
                    "count": len(names),
                    "candidates": names[:10]
                }
        
        return result
    
    def _handle_summary(self, resumes: List[Dict], query_data: Dict, query: str) -> Dict:
        target = query_data.get("summary_target", "")
        
        matching_resumes = []
        for resume in resumes:
            if target.lower() in resume["resume"].lower() or target.lower() == "all":
                matching_resumes.append(resume)
                if target.lower() != "all":
                    break
        
        if not matching_resumes:
            return {
                "query_type": "summary",
                "result": f"No resume found for '{target}'"
            }
        
        resumes_text = "\n\n---\n\n".join([r["resume"] for r in matching_resumes[:5]])
        
        prompt = f"""
Based on the following resume(s), provide a concise summary addressing the user's query: "{query}"

Resumes:
{resumes_text}

Provide a clear, structured summary in 3-5 sentences.
"""
        
        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            
            return {
                "query_type": "summary",
                "target": target,
                "summary": response.text.strip(),
                "resumes_count": len(matching_resumes)
            }
        except Exception as e:
            self.log(f"Error generating summary: {e}")
            return {"query_type": "summary", "error": str(e)}
    
    def _handle_comparison(self, resumes: List[Dict], query_data: Dict, query: str) -> Dict:
        targets = query_data.get("comparison_targets", [])
        
        comparison_resumes = []
        for target in targets:
            for resume in resumes:
                if target.lower() in resume["resume"].lower():
                    comparison_resumes.append(resume)
                    break
        
        if len(comparison_resumes) < 2:
            return {
                "query_type": "comparison",
                "result": "Need at least 2 resumes to compare"
            }
        
        resumes_text = "\n\n---\n\n".join([r["resume"] for r in comparison_resumes])
        
        prompt = f"""
Compare the following resumes based on the user's query: "{query}"

Resumes to compare:
{resumes_text}

Provide a detailed comparison covering:
1. Key similarities
2. Key differences
3. Strengths of each candidate
4. Which candidate might be better for what type of role

Keep the comparison clear and structured.
"""
        
        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            
            return {
                "query_type": "comparison",
                "targets": targets,
                "comparison": response.text.strip(),
                "resumes_compared": len(comparison_resumes)
            }
        except Exception as e:
            self.log(f"Error generating comparison: {e}")
            return {"query_type": "comparison", "error": str(e)}
    
    def _handle_meta(self, resumes: List[Dict], query_data: Dict, query: str) -> Dict:
        meta_query = query_data.get("meta_query", "")
        
        if meta_query == "count":
            return {
                "query_type": "meta",
                "result": f"Total resumes in system: {len(resumes)}"
            }
        
        all_fields = []
        for resume in resumes:
            fields = {}
            for line in resume["resume"].split("\n"):
                if ":" in line:
                    key, value = line.split(":", 1)
                    fields[key.strip()] = value.strip()
            all_fields.append(fields)
        
        resumes_summary = "\n".join([r["resume"][:500] for r in resumes[:20]])
        
        prompt = f"""
Based on the resume database, answer this meta query: "{query}"

Sample of resumes:
{resumes_summary}

Total resumes: {len(resumes)}

Provide a concise, data-driven answer.
"""
        
        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt
            )
            
            return {
                "query_type": "meta",
                "result": response.text.strip()
            }
        except Exception as e:
            self.log(f"Error handling meta query: {e}")
            return {"query_type": "meta", "error": str(e)}

class RankingAgent(BaseAgent):
    def __init__(self):
        super().__init__("RankingAgent")
    
    def execute(self, results: Dict[int, float], top_k: int = 5) -> List[int]:
        self.log(f"Ranking {len(results)} results")
        sorted_results = sorted(results.items(), key=lambda x: x[1])
        top_ids = [rid for rid, _ in sorted_results[:top_k]]
        self.log(f"Selected top {len(top_ids)} results")
        return top_ids

class ResumeParserAgent(BaseAgent):
    def __init__(self):
        super().__init__("ResumeParserAgent")
    
    def execute(self, resume_text: str) -> Dict[str, str]:
        fields = {}
        for line in resume_text.split("\n"):
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip()] = value.strip()
        return fields

class ResumeSystemOrchestrator:
    """Main orchestrator that routes queries to appropriate agents"""
    
    def __init__(self, api_key: str, csv_file: str = "resumes.csv", embeddings_dir: str = "embeddings"):
        print("\n" + "="*60)
        print("Initializing Enhanced Universal Multi-Agent Resume System")
        print("with Local Embedding Storage")
        print("="*60)
        
        self.client = genai.Client(api_key=api_key)
        
        self.extraction_agent = PDFExtractionAgent()
        self.structuring_agent = ResumeStructuringAgent(self.client)
        self.storage_agent = StorageAgent(csv_file)
        self.embedding_agent = EmbeddingAgent(embeddings_dir=embeddings_dir)
        self.vector_store_agent = VectorStoreAgent()
        
        self.query_agent = UniversalQueryAgent(self.client)
        self.filter_agent = AdvancedFilterAgent()
        self.ranking_agent = RankingAgent()
        self.parser_agent = ResumeParserAgent()
        self.llm_agent = LLMAgent(self.client)
        
        # Load existing embeddings and rebuild index
        self._initialize_from_storage()
        
        print("All agents initialized successfully")
        print(f"Loaded {self.vector_store_agent.index.ntotal} resumes from storage")
        print("="*60 + "\n")
    
    def _initialize_from_storage(self):
        """Initialize the system from stored data"""
        print("\n[ORCHESTRATOR] Loading existing data from storage...")
        
        # Load all embeddings from disk
        embeddings_dict = self.embedding_agent.load_all_embeddings()
        
        if embeddings_dict:
            print(f"[ORCHESTRATOR] Found {len(embeddings_dict)} stored embeddings")
            # Rebuild the FAISS index
            self.vector_store_agent.rebuild_index(embeddings_dict)
        else:
            print("[ORCHESTRATOR] No existing embeddings found. Starting fresh.")
    
    def process_resume(self, file_path: str) -> Dict:
        print("\n[ORCHESTRATOR] Starting resume processing pipeline")
        
        # Extract and structure resume
        raw_text = self.extraction_agent.execute(file_path)
        structured_text = self.structuring_agent.execute(raw_text)
        
        # Save to CSV
        resume_id = self.storage_agent.execute(structured_text)
        
        # Generate and save embedding
        embedding = self.embedding_agent.execute(structured_text)
        self.embedding_agent.save_embedding(embedding, resume_id)
        
        # Add to vector store
        self.vector_store_agent.execute(embedding, resume_id)
        
        print(f"[ORCHESTRATOR] Pipeline complete. Resume ID: {resume_id}")
        print(f"[ORCHESTRATOR] Embedding saved to: {self.embedding_agent.embeddings_dir}/embedding_{resume_id}.pkl")
        print(f"[ORCHESTRATOR] FAISS index updated and saved\n")
        
        return {
            "id": resume_id,
            "resume": structured_text
        }
    
    def search_resumes(self, query: str, top_k: int = None) -> Dict:
        print("\n[ORCHESTRATOR] Starting universal search pipeline")
        print(f"[ORCHESTRATOR] Query: {query}")
        
        query_data = self.query_agent.execute(query)
        query_type = query_data.get("query_type", "semantic")
        
        if top_k is None:
            if query_data.get("top_k"):
                top_k = query_data["top_k"]
            else:
                top_k = 10000
        elif query_data.get("top_k"):
            top_k = query_data["top_k"]
        
        print(f"[ORCHESTRATOR] Detected query type: {query_type}")
        print(f"[ORCHESTRATOR] Result limit: {top_k if top_k < 10000 else 'ALL'}")
        
        all_resumes = self.storage_agent.load_all_resumes()
        
        if query_type == "filter":
            return self._handle_filter_query(query, query_data, all_resumes, top_k)
        
        elif query_type == "ranking":
            return self._handle_ranking_query(query, query_data, all_resumes, top_k)
        
        elif query_type in ["summary", "comparison", "meta"]:
            result = self.llm_agent.execute(query_type, all_resumes, query_data, query)
            return result
        
        elif query_type in ["list_names", "summary_all", "summary_by_category"]:
            result = self.llm_agent.execute(query_type, all_resumes, query_data, query)
            return result
        
        else:
            return self._handle_semantic_query(query, all_resumes, top_k)
    
    def _handle_filter_query(self, query: str, query_data: Dict, all_resumes: List[Dict], top_k: int) -> Dict:
        print("[ORCHESTRATOR] Using FILTER-based search")
        
        filter_criteria = query_data.get("filter_criteria", {})
        filtered_ids = self.filter_agent.execute(all_resumes, filter_criteria)
        
        if not filtered_ids:
            print("[ORCHESTRATOR] No resumes matched the filter criteria")
            return {
                "query_type": "filter",
                "query": query,
                "filter_criteria": filter_criteria,
                "top_results": [],
                "total_matches": 0
            }
        
        if top_k < 10000:
            filtered_ids = filtered_ids[:top_k]
        
        table_results = []
        for row in all_resumes:
            try:
                rid = int(row["id"])
                if rid in filtered_ids:
                    fields = self.parser_agent.execute(row["resume"])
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
            except Exception as e:
                print(f"[ORCHESTRATOR] Error parsing resume {row.get('id')}: {e}")
        
        print(f"[ORCHESTRATOR] Filter search complete. Found {len(table_results)} results\n")
        
        return {
            "query_type": "filter",
            "query": query,
            "filter_criteria": filter_criteria,
            "top_results": table_results,
            "total_matches": len(filtered_ids),
            "showing": len(table_results)
        }
    
    def _handle_ranking_query(self, query: str, query_data: Dict, all_resumes: List[Dict], top_k: int) -> Dict:
        print("[ORCHESTRATOR] Using RANKING-based search")
        
        filter_criteria = query_data.get("filter_criteria", {})
        
        if filter_criteria:
            filtered_ids = self.filter_agent.execute(all_resumes, filter_criteria)
            candidate_resumes = [r for r in all_resumes if int(r["id"]) in filtered_ids]
        else:
            candidate_resumes = all_resumes
        
        if not candidate_resumes:
            return {
                "query_type": "ranking",
                "query": query,
                "top_results": [],
                "total_candidates": 0
            }
        
        query_embedding = self.embedding_agent.execute(query)
        
        results_dict = {}
        for resume in candidate_resumes:
            try:
                rid = int(resume["id"])
                resume_embedding = self.embedding_agent.load_embedding(rid)
                if resume_embedding is None:
                    resume_embedding = self.embedding_agent.execute(resume["resume"])
                    self.embedding_agent.save_embedding(resume_embedding, rid)
                
                distance = np.linalg.norm(query_embedding - resume_embedding)
                results_dict[rid] = float(distance)
            except Exception as e:
                print(f"[ORCHESTRATOR] Error processing resume {resume.get('id')}: {e}")
        
        if top_k >= 10000:
            top_k = len(results_dict)
        
        top_ids = self.ranking_agent.execute(results_dict, top_k)
        
        table_results = []
        for row in all_resumes:
            try:
                rid = int(row["id"])
                if rid in top_ids:
                    fields = self.parser_agent.execute(row["resume"])
                    table_results.append({
                        "ID": rid,
                        "Rank": top_ids.index(rid) + 1,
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
            except Exception as e:
                print(f"[ORCHESTRATOR] Error parsing resume {row.get('id')}: {e}")
        
        table_results.sort(key=lambda x: x["Rank"])
        
        print(f"[ORCHESTRATOR] Ranking complete. Found {len(table_results)} results\n")
        
        return {
            "query_type": "ranking",
            "query": query,
            "filter_criteria": filter_criteria,
            "top_results": table_results,
            "total_candidates": len(candidate_resumes),
            "showing": len(table_results)
        }
    
    def _handle_semantic_query(self, query: str, all_resumes: List[Dict], top_k: int) -> Dict:
        print("[ORCHESTRATOR] Using SEMANTIC search")
        
        query_embedding = self.embedding_agent.execute(query)
        
        if top_k >= 10000:
            top_k = min(len(all_resumes), 50)
        
        search_results = self.vector_store_agent.search(query_embedding, top_k)
        
        top_ids = [rid for rid, _ in search_results]
        
        table_results = []
        for row in all_resumes:
            try:
                rid = int(row["id"])
                if rid in top_ids:
                    fields = self.parser_agent.execute(row["resume"])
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
            except Exception as e:
                print(f"[ORCHESTRATOR] Error parsing resume {row.get('id')}: {e}")
        
        table_results.sort(key=lambda x: top_ids.index(x["ID"]))
        
        print(f"[ORCHESTRATOR] Semantic search complete. Found {len(table_results)} results\n")
        
        return {
            "query_type": "semantic",
            "query": query,
            "top_results": table_results,
            "showing": len(table_results)
        }

# FastAPI Application
app = FastAPI(title="Enhanced Universal Multi-Agent Resume Search System with Local Storage")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = ResumeSystemOrchestrator(api_key=API_KEY)

@app.post("/upload_resume/")
async def upload_resume(file: UploadFile = File(...)):
    """Upload and process a resume PDF"""
    temp_file_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(await file.read())
            temp_file_path = tmp.name
        
        result = orchestrator.process_resume(temp_file_path)
        
        return JSONResponse(content=result)
    
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e)})
    
    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            os.remove(temp_file_path)

@app.post("/search_resume/")
async def search_resume(query: str = Query(...), top_k: int = None):
    """Enhanced universal search endpoint with local embedding storage"""
    try:
        result = orchestrator.search_resumes(query, top_k)
        return JSONResponse(content=result)
    
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/health")
async def health():
    """Health check endpoint"""
    return {
        "status": "ok",
        "system": "Enhanced Universal Multi-Agent Resume Search",
        "version": "2.3-local-storage",
        "storage": {
            "embeddings_stored": len(orchestrator.embedding_agent.load_all_embeddings()),
            "faiss_index_vectors": orchestrator.vector_store_agent.index.ntotal,
            "embeddings_directory": orchestrator.embedding_agent.embeddings_dir,
            "faiss_index_file": orchestrator.vector_store_agent.index_file,
        },
        "agents": [
            "PDFExtractionAgent",
            "ResumeStructuringAgent",
            "StorageAgent",
            "EmbeddingAgent (with local storage)",
            "VectorStoreAgent (with local storage)",
            "UniversalQueryAgent",
            "AdvancedFilterAgent",
            "RankingAgent",
            "ResumeParserAgent",
            "LLMAgent"
        ],
        "total_resumes": orchestrator.vector_store_agent.index.ntotal,
        "supported_query_types": [
            "filter",
            "semantic",
            "ranking",
            "summary",
            "comparison",
            "meta",
            "list_names",
            "summary_all",
            "summary_by_category"
        ]
    }

@app.get("/stats")
async def get_stats():
    """Get comprehensive system statistics"""
    all_resumes = orchestrator.storage_agent.load_all_resumes()
    embeddings_dict = orchestrator.embedding_agent.load_all_embeddings()
    
    all_fields = []
    for resume in all_resumes:
        fields = {}
        for line in resume["resume"].split("\n"):
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip()] = value.strip()
        all_fields.append(fields)
    
    job_titles = {}
    for fields in all_fields:
        title = fields.get("Job Title", "").strip()
        if title:
            job_titles[title] = job_titles.get(title, 0) + 1
    
    institutions = {}
    for fields in all_fields:
        school = fields.get("School Name", "").strip()
        if school:
            school_lower = school.lower()
            if "iit" in school_lower:
                category = "IIT"
            elif "nit" in school_lower:
                category = "NIT"
            elif "bits" in school_lower:
                category = "BITS"
            elif "iiit" in school_lower:
                category = "IIIT"
            elif "iisc" in school_lower:
                category = "IISC"
            else:
                category = "Other"
            
            institutions[category] = institutions.get(category, 0) + 1
    
    experience_levels = {"Freshers": 0, "Junior": 0, "Mid": 0, "Senior": 0}
    for fields in all_fields:
        exp_str = fields.get("Experience (in years)", "")
        match = re.search(r'(\d+(?:\.\d+)?)', exp_str)
        if match:
            exp_years = float(match.group(1))
        elif "fresher" in exp_str.lower():
            exp_years = 0
        else:
            continue
        
        if exp_years == 0:
            experience_levels["Freshers"] += 1
        elif exp_years <= 3:
            experience_levels["Junior"] += 1
        elif exp_years <= 7:
            experience_levels["Mid"] += 1
        else:
            experience_levels["Senior"] += 1
    
    return {
        "total_resumes_indexed": orchestrator.vector_store_agent.index.ntotal,
        "total_resumes_stored": len(all_resumes),
        "total_embeddings_saved": len(embeddings_dict),
        "storage_info": {
            "embeddings_directory": orchestrator.embedding_agent.embeddings_dir,
            "faiss_index_file": orchestrator.vector_store_agent.index_file,
            "csv_file": orchestrator.storage_agent.csv_file
        },
        "vector_dimension": orchestrator.embedding_agent.embedding_dim,
        "available_agents": 10,
        "unique_job_titles": len(job_titles),
        "top_job_titles": sorted(job_titles.items(), key=lambda x: x[1], reverse=True)[:5],
        "institution_distribution": institutions,
        "experience_distribution": experience_levels
    }

@app.post("/rebuild_index")
async def rebuild_index():
    """Rebuild FAISS index from stored embeddings"""
    try:
        print("\n[API] Rebuilding FAISS index from stored embeddings...")
        embeddings_dict = orchestrator.embedding_agent.load_all_embeddings()
        
        if not embeddings_dict:
            return JSONResponse(content={
                "status": "error",
                "message": "No stored embeddings found to rebuild index"
            })
        
        orchestrator.vector_store_agent.rebuild_index(embeddings_dict)
        
        return JSONResponse(content={
            "status": "success",
            "message": f"Successfully rebuilt index with {len(embeddings_dict)} embeddings",
            "total_vectors": orchestrator.vector_store_agent.index.ntotal
        })
    
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/")
async def root():
    """Root endpoint with comprehensive API documentation"""
    return {
        "message": "Enhanced Universal Multi-Agent Resume Search System with Local Storage",
        "version": "2.3-local-storage",
        "features": [
            "Local embedding storage using pickle files",
            "Persistent FAISS index storage",
            "Automatic index rebuilding on startup",
            "Advanced skill detection with synonyms",
            "Comprehensive institution filtering",
            "Gender-based filtering",
            "Domain expertise filtering",
            "Natural language queries",
            "Multi-criteria filtering"
        ],
        "storage": {
            "embeddings": "Stored in ./embeddings/ directory as .pkl files",
            "faiss_index": "Stored as faiss_index.bin",
            "id_mapping": "Stored as id_mapping.pkl",
            "resumes": "Stored in resumes.csv"
        },
        "endpoints": {
            "POST /upload_resume/": "Upload a resume PDF",
            "POST /search_resume/": "Universal search with all query types",
            "GET /health": "System health check",
            "GET /stats": "Database statistics",
            "POST /rebuild_index": "Rebuild FAISS index from stored embeddings"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)