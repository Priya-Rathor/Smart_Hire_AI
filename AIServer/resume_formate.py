import os
import csv
import numpy as np
import fitz
import faiss
from abc import ABC, abstractmethod
from typing import List, Dict
from sentence_transformers import SentenceTransformer
from google import genai
from fastapi import FastAPI , UploadFile, File
from dotenv import load_dotenv
from fastapi.responses import JSONResponse
import tempfile
import traceback
from typing import TypedDict
from langgraph.graph import  StateGraph, END

load_dotenv()

app = FastAPI()




API_KEY = os.getenv("GEMINI_API_KEY") or "AIzaSyCXf--84mjTCXxq_3QOQj2nvAaBnnnQs9Q"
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




class VectorStoreAgent(BaseAgent):
    def __init__(self, dimension: int = 384):
        super().__init__("VectorStoreAgent")
        self.index = faiss.IndexFlatL2(dimension)
        self.resume_ids = []
    
    def execute(self, embedding: np.ndarray, resume_id: int):
        self.log(f"Adding embedding for resume ID: {resume_id}")
        self.index.add(np.array([embedding]))
        self.resume_ids.append(resume_id)
    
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



class EmbeddingAgent(BaseAgent):
    def __init__(self, model_name: str = 'all-MiniLM-L6-v2'):
        super().__init__("EmbeddingAgent")
        self.log(f"Loading embedding model: {model_name}")
        self.model = SentenceTransformer(model_name)
        self.embedding_dim = 384
    
    def execute(self, text: str) -> np.ndarray:
        embedding = self.model.encode(text)
        return np.array(embedding, dtype='float32')
    
    def batch_execute(self, texts: List[str]) -> np.ndarray:
        self.log(f"Generating {len(texts)} embeddings")
        embeddings = self.model.encode(texts)
        return np.array(embeddings, dtype='float32')



class ResumeFormatOrchestrator:

    """Main orchestrator that routes queries to appropriate agents"""
    
    def __init__(self, api_key: str, csv_file: str = "resumes.csv"):
        print("\n" + "="*60)
        print("Initializing Enhanced Universal Multi-Agent Resume System")
        print("="*60)
        
        self.client = genai.Client(api_key=api_key)
        
        self.extraction_agent = PDFExtractionAgent()
        self.structuring_agent = ResumeStructuringAgent(self.client)
        self.storage_agent = StorageAgent(csv_file)
        self.embedding_agent = EmbeddingAgent()
        self.vector_store_agent = VectorStoreAgent(self.embedding_agent.embedding_dim)
        

        print("All agents initialized successfully")
        print("="*60 + "\n")
    
    def process_resume(self, file_path: str) -> Dict:
        print("\n[ORCHESTRATOR] Starting resume processing pipeline")
        
        final_state =resume_graph_executor.invoke({
            "file_path":file_path,
            "extraction_agent":self.extraction_agent,
            "structuring_agent": self.structuring_agent,
            "storage_agent":self.storage_agent,
            "embedding_agent":self.embedding_agent,
            "vector_store_agent":self.vector_store_agent
                })
        
        
        return {
            "id": final_state["resume_id"],
            "resume":final_state["structured_text"],
        }
    
orchestrator = ResumeFormatOrchestrator(api_key=API_KEY)

#--------------------------------------------------------------
#    Using in Graph 
#--------------------------------------------------------------

class ResumeGraphState(TypedDict):
    file_path: str
    raw_text: str
    structured_text: str
    resume_id: int
    embedding: np.ndarray

    extraction_agent: PDFExtractionAgent
    structuring_agent: ResumeStructuringAgent
    storage_agent: StorageAgent
    embedding_agent: EmbeddingAgent
    vector_store_agent: VectorStoreAgent



def extract_pdf(state: ResumeGraphState):
    raw_text = state["extraction_agent"].execute(state["file_path"])
    return {"raw_text": raw_text}



def structure_resume(state: ResumeGraphState):
    structured = state["structuring_agent"].execute(state["raw_text"])
    return {"structured_text": structured}


def store_resume(state: ResumeGraphState):
    resume_id = state["storage_agent"].execute(state["structured_text"])
    return {"resume_id": resume_id}


def embed_resume(state: ResumeGraphState):
    embedding = state["embedding_agent"].execute(state["structured_text"])
    return {"embedding": embedding}


def index_resume(state: ResumeGraphState):
    state["vector_store_agent"].execute(
        state["embedding"],
        state["resume_id"]
    )
    return {}






resume_graph = StateGraph(ResumeGraphState)

resume_graph.add_node("extract_pdf",extract_pdf)
resume_graph.add_node("structure_resume",structure_resume)
resume_graph.add_node("store_resume",store_resume)
resume_graph.add_node("embed_resume",embed_resume)
resume_graph.add_node("index_resume",index_resume)

resume_graph.set_entry_point("extract_pdf")

resume_graph.add_edge("extract_pdf", "structure_resume")
resume_graph.add_edge("structure_resume", "store_resume")
resume_graph.add_edge("store_resume", "embed_resume")
resume_graph.add_edge("embed_resume", "index_resume")
resume_graph.add_edge("index_resume", END)


resume_graph_executor = resume_graph.compile()


@app.post("/upload_resume/")
async def upload_resume(file: UploadFile = File(...)):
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



