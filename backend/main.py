# from fastapi import FastAPI, Depends, HTTPException
# from fastapi.middleware.cors import CORSMiddleware
# from pydantic import BaseModel
# from typing import List, Optional
# from routes.protected import router as protected_router
# from auth.firebase_auth import verify_token
# from fetch_papers import fetch_papers
# from rank_papers import rank_papers
# from rag_service import process_pdf_and_create_vectorstore, answer_question_with_rag, get_paper_id_from_url
# import os
# from motor.motor_asyncio import AsyncIOMotorClient
# from dotenv import load_dotenv
# from datetime import datetime, timezone

# load_dotenv()

# app = FastAPI()

# # MongoDB setup
# MONGO_URL = os.getenv('MONGO_URL', 'mongodb://localhost:27017/')
# DATABASE_NAME = os.getenv('DATABASE_NAME', 'research_assistant')
# client = AsyncIOMotorClient(MONGO_URL)
# db = client[DATABASE_NAME]

# # Enable CORS
# origins = [os.getenv('FRONTEND_URL', 'http://localhost:5173')]
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=origins,
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# # Include protected routes
# app.include_router(protected_router)

# # Request/Response models
# class SearchRequest(BaseModel):
#     query: str

# class FetchPaperRequest(BaseModel):
#     pdf_url: str
#     paper_title: str

# class QuestionRequest(BaseModel):
#     pdf_url: str
#     question: str

# class SavePaperRequest(BaseModel):
#     paper: dict

# @app.get("/api/health")
# async def health_check():
#     return {"status": "healthy"}

# @app.post("/api/search")
# async def search_papers(request: SearchRequest, decoded=Depends(verify_token)):
#     """Search and rank papers from Semantic Scholar"""
#     query = request.query
#     if not query:
#         raise HTTPException(status_code=400, detail="Query cannot be empty")
    
#     try:
#         # Fetch papers
#         papers = fetch_papers(query)
        
#         # Rank papers
#         ranked_papers = rank_papers(query, papers, top_k=10)
        
#         # Save search to user history
#         user_id = decoded['uid']
#         await db.searches.insert_one({
#             "user_id": user_id,
#             "query": query,
#             "results": ranked_papers,
#             "timestamp": datetime.now(timezone.utc).isoformat()
#         })
        
#         return {"results": ranked_papers}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @app.post("/api/fetch-paper")
# async def fetch_paper(request: FetchPaperRequest, decoded=Depends(verify_token)):
#     """Download and process a paper's PDF for RAG"""
#     pdf_url = request.pdf_url
    
#     if not pdf_url:
#         raise HTTPException(status_code=400, detail="PDF URL is required")
    
#     try:
#         # Generate paper ID
#         paper_id = get_paper_id_from_url(pdf_url)
        
#         # Process PDF and create vector store
#         success = process_pdf_and_create_vectorstore(pdf_url, paper_id)
        
#         if not success:
#             raise HTTPException(status_code=500, detail="Failed to process PDF")
        
#         return {
#             "success": True,
#             "paper_id": paper_id,
#             "message": "Paper processed successfully"
#         }
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @app.post("/api/ask-question")
# async def ask_question(request: QuestionRequest, decoded=Depends(verify_token)):
#     """Ask a question about a paper using RAG"""
#     pdf_url = request.pdf_url
#     question = request.question
    
#     if not pdf_url or not question:
#         raise HTTPException(status_code=400, detail="PDF URL and question are required")
    
#     try:
#         # Generate paper ID
#         paper_id = get_paper_id_from_url(pdf_url)
        
#         # Get answer using RAG
#         answer = await answer_question_with_rag(paper_id, question)
        
#         # Save Q&A to user history
#         user_id = decoded['uid']
#         await db.qa_history.insert_one({
#             "user_id": user_id,
#             "paper_id": paper_id,
#             "pdf_url": pdf_url,
#             "question": question,
#             "answer": answer,
#             "timestamp": datetime.now(timezone.utc).isoformat()
#         })
        
#         return {"answer": answer}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @app.post("/api/user/save-paper")
# async def save_paper(request: SavePaperRequest, decoded=Depends(verify_token)):
#     """Save a paper to user's history"""
#     user_id = decoded['uid']
#     paper = request.paper
    
#     try:
#         # Check if paper already exists for this user
#         existing = await db.user_papers.find_one({
#             "user_id": user_id,
#             "paper.url": paper.get('url')
#         })
        
#         if existing:
#             return {"success": True, "message": "Paper already in history"}
        
#         # Save paper
#         await db.user_papers.insert_one({
#             "user_id": user_id,
#             "paper": paper,
#             "saved_at": datetime.now(timezone.utc).isoformat()
#         })
        
#         return {"success": True, "message": "Paper saved successfully"}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @app.get("/api/user/papers")
# async def get_user_papers(decoded=Depends(verify_token)):
#     """Get all papers saved by the user"""
#     user_id = decoded['uid']
    
#     try:
#         papers = await db.user_papers.find(
#             {"user_id": user_id}
#         ).sort("saved_at", -1).to_list(length=100)
        
#         # Convert ObjectId to string for JSON serialization
#         for paper in papers:
#             paper['_id'] = str(paper['_id'])
        
#         return {"papers": papers}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @app.get("/api/user/search-history")
# async def get_search_history(decoded=Depends(verify_token)):
#     """Get user's search history"""
#     user_id = decoded['uid']
    
#     try:
#         searches = await db.searches.find(
#             {"user_id": user_id}
#         ).sort("timestamp", -1).limit(20).to_list(length=20)
        
#         # Convert ObjectId to string
#         for search in searches:
#             search['_id'] = str(search['_id'])
        
#         return {"searches": searches}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
import asyncio
import httpx
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from routes.protected import router as protected_router
from auth.firebase_auth import verify_token
from rank_papers import rank_papers
from rag_service import process_pdf_and_create_vectorstore, answer_question_with_rag, get_paper_id_from_url
<<<<<<< HEAD
from enhanced_rag_service import (
    process_paper_with_source_priority,
    answer_question_with_enhanced_rag,
    get_paper_id_from_url as get_enhanced_paper_id,
    store_paper_metadata,
    get_paper_metadata,
    vector_stores as enhanced_vector_stores
)
from multi_paper_comparison import compare_multiple_papers, synthesize_across_papers
=======
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
from datetime import datetime, timezone

load_dotenv()

app = FastAPI()

# MongoDB setup
MONGO_URL = os.getenv('MONGO_URL', 'mongodb://localhost:27017/')
DATABASE_NAME = os.getenv('DATABASE_NAME', 'research_assistant')
client = AsyncIOMotorClient(MONGO_URL)
db = client[DATABASE_NAME]

# Enable CORS
origins = [os.getenv('FRONTEND_URL', 'http://localhost:3000')]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include protected routes
app.include_router(protected_router)

# Request/Response models
class SearchRequest(BaseModel):
    query: str

class FetchPaperRequest(BaseModel):
    pdf_url: str
    paper_title: str

class QuestionRequest(BaseModel):
    pdf_url: str
    question: str

class SavePaperRequest(BaseModel):
    paper: dict

<<<<<<< HEAD
class EnhancedQuestionRequest(BaseModel):
    pdf_url: str
    question: str
    paper_info: Optional[dict] = None

class ComparisonRequest(BaseModel):
    paper_ids: List[str]
    papers_info: List[dict]
    comparison_query: str

class SynthesisRequest(BaseModel):
    paper_ids: List[str]
    papers_info: List[dict]
    synthesis_query: str

=======
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
# -----------------------
# Async fetch papers
# -----------------------
async def fetch_papers(query: str, retries=5, delay=5):
<<<<<<< HEAD
    """Async fetch papers from Semantic Scholar with enhanced metadata."""
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "fields": "title,abstract,authors,url,year,citationCount,openAccessPdf,externalIds,publicationTypes,venue",
=======
    """Async fetch papers from Semantic Scholar with retries."""
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "fields": "title,abstract,authors,url,year",
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
        "limit": 20,
    }

    async with httpx.AsyncClient(timeout=30) as client:
        for attempt in range(retries):
            try:
                response = await client.get(url, params=params)
                if response.status_code == 200:
                    data = response.json()
<<<<<<< HEAD
                    papers = []
                    for p in data.get("data", []):
                        # Extract PDF URL if available
                        pdf_url = None
                        open_access = p.get("openAccessPdf")
                        if open_access and open_access.get("url"):
                            pdf_url = open_access["url"]
                        
                        papers.append({
=======
                    papers = [
                        {
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
                            "title": p.get("title"),
                            "abstract": p.get("abstract"),
                            "authors": ", ".join([a["name"] for a in p.get("authors", [])]),
                            "year": p.get("year"),
                            "url": p.get("url"),
<<<<<<< HEAD
                            "pdf_url": pdf_url,
                            "citation_count": p.get("citationCount", 0),
                            "venue": p.get("venue"),
                            "external_ids": p.get("externalIds", {}),
                            "publication_types": p.get("publicationTypes", []),
                            "open_access": pdf_url is not None
                        })
=======
                        }
                        for p in data.get("data", [])
                    ]
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
                    print(f"[DEBUG] Fetched {len(papers)} papers for query: '{query}'")
                    return papers
                elif response.status_code == 429:
                    print(f"[WARN] Rate limited. Retrying in {delay}s...")
                    await asyncio.sleep(delay)
                    delay *= 2
                else:
                    print(f"[ERROR] Semantic Scholar API returned {response.status_code}")
                    raise Exception(f"Semantic Scholar API error: {response.status_code}")
            except Exception as e:
                print(f"[ERROR] Fetch attempt {attempt + 1} failed: {e}")
                await asyncio.sleep(delay)
                delay *= 2

    raise Exception("Failed to fetch papers after retries")

# -----------------------
# Health check
# -----------------------
@app.get("/api/health")
async def health_check():
    return {"status": "healthy"}

# -----------------------
# Search papers endpoint
# -----------------------
@app.post("/api/search")
async def search_papers(request: SearchRequest, decoded=Depends(verify_token)):
    query = request.query
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    try:
        # Async fetch papers
        papers = await fetch_papers(query)

        # Rank papers
        ranked_papers = rank_papers(query, papers, top_k=10)
        print(f"[DEBUG] Ranked {len(ranked_papers)} papers")

        # Save search to MongoDB
        user_id = decoded['uid']
        await db.searches.insert_one({
            "user_id": user_id,
            "query": query,
            "results": ranked_papers,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })

        return {"results": ranked_papers}
    except Exception as e:
        print(f"[ERROR] Search endpoint failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
<<<<<<< HEAD
# Fetch and process paper (LEGACY - for backwards compatibility)
=======
# Fetch and process paper
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
# -----------------------
@app.post("/api/fetch-paper")
async def fetch_paper(request: FetchPaperRequest, decoded=Depends(verify_token)):
    pdf_url = request.pdf_url
    if not pdf_url:
        raise HTTPException(status_code=400, detail="PDF URL is required")
    
    try:
        paper_id = get_paper_id_from_url(pdf_url)
        success = process_pdf_and_create_vectorstore(pdf_url, paper_id)
        if not success:
            raise HTTPException(status_code=500, detail="Failed to process PDF")
        return {
            "success": True,
            "paper_id": paper_id,
            "message": "Paper processed successfully"
        }
    except Exception as e:
        print(f"[ERROR] Fetch-paper failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
<<<<<<< HEAD
# Enhanced fetch with source priority pipeline
# -----------------------
@app.post("/api/fetch-paper-enhanced")
async def fetch_paper_enhanced(request: FetchPaperRequest, decoded=Depends(verify_token)):
    """
    Fetch paper using source priority pipeline:
    1. Semantic Scholar PDF
    2. arXiv PDF
    3. Metadata only
    """
    pdf_url = request.pdf_url
    paper_title = request.paper_title
    
    if not pdf_url:
        raise HTTPException(status_code=400, detail="PDF URL is required")
    
    try:
        paper_id = get_enhanced_paper_id(pdf_url)
        
        # Create paper info dict
        paper_info = {
            'url': pdf_url,
            'title': paper_title,
            'authors': '',  # Will be populated if available
            'year': '',
            'abstract': ''
        }
        
        # Try to get more info from the request if available
        # (Frontend should pass this)
        
        # Process with source priority
        vector_store, source_type = process_paper_with_source_priority(paper_info, paper_id)
        
        # Store vector store
        enhanced_vector_stores[paper_id] = vector_store
        
        # Store metadata
        store_paper_metadata(paper_id, paper_info)
        
        return {
            "success": True,
            "paper_id": paper_id,
            "source_type": source_type,
            "message": f"Paper processed successfully using {source_type}"
        }
        
    except Exception as e:
        print(f"[ERROR] Enhanced fetch-paper failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
# Ask question using RAG (LEGACY)
=======
# Ask question using RAG
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
# -----------------------
@app.post("/api/ask-question")
async def ask_question(request: QuestionRequest, decoded=Depends(verify_token)):
    pdf_url = request.pdf_url
    question = request.question
    if not pdf_url or not question:
        raise HTTPException(status_code=400, detail="PDF URL and question are required")

    try:
        paper_id = get_paper_id_from_url(pdf_url)
        answer = await answer_question_with_rag(paper_id, question)

        # Save Q&A
        user_id = decoded['uid']
        await db.qa_history.insert_one({
            "user_id": user_id,
            "paper_id": paper_id,
            "pdf_url": pdf_url,
            "question": question,
            "answer": answer,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })

        return {"answer": answer}
    except Exception as e:
        print(f"[ERROR] Ask-question failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
<<<<<<< HEAD
# Enhanced Q&A with confidence and citations
# -----------------------
@app.post("/api/ask-question-enhanced")
async def ask_question_enhanced(request: EnhancedQuestionRequest, decoded=Depends(verify_token)):
    """
    Ask question with enhanced RAG:
    - Source priority pipeline
    - Confidence scoring (0-100%)
    - Inline citations
    """
    pdf_url = request.pdf_url
    question = request.question
    paper_info = request.paper_info
    
    if not pdf_url or not question:
        raise HTTPException(status_code=400, detail="PDF URL and question are required")
    
    try:
        paper_id = get_enhanced_paper_id(pdf_url)
        
        # Get paper metadata if not provided
        if not paper_info:
            paper_info = get_paper_metadata(paper_id)
        
        # Get enhanced answer
        result = await answer_question_with_enhanced_rag(paper_id, question, paper_info)
        
        # Save Q&A with enhanced data
        user_id = decoded['uid']
        await db.qa_history.insert_one({
            "user_id": user_id,
            "paper_id": paper_id,
            "pdf_url": pdf_url,
            "question": question,
            "answer": result['answer'],
            "confidence": result['confidence'],
            "source_type": result['source_type'],
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        
        return result
        
    except Exception as e:
        print(f"[ERROR] Enhanced ask-question failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
# Multi-paper comparison
# -----------------------
@app.post("/api/compare-papers")
async def compare_papers(request: ComparisonRequest, decoded=Depends(verify_token)):
    """
    Compare multiple papers on a specific aspect
    """
    paper_ids = request.paper_ids
    papers_info = request.papers_info
    comparison_query = request.comparison_query
    
    if not paper_ids or len(paper_ids) < 2:
        raise HTTPException(status_code=400, detail="At least 2 paper IDs required")
    
    if not comparison_query:
        raise HTTPException(status_code=400, detail="Comparison query is required")
    
    try:
        result = await compare_multiple_papers(paper_ids, papers_info, comparison_query)
        
        # Save comparison to history
        user_id = decoded['uid']
        await db.comparisons.insert_one({
            "user_id": user_id,
            "paper_ids": paper_ids,
            "comparison_query": comparison_query,
            "result": result,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        
        return result
        
    except Exception as e:
        print(f"[ERROR] Compare papers failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
# Multi-paper synthesis
# -----------------------
@app.post("/api/synthesize-papers")
async def synthesize_papers(request: SynthesisRequest, decoded=Depends(verify_token)):
    """
    Synthesize information across multiple papers
    """
    paper_ids = request.paper_ids
    papers_info = request.papers_info
    synthesis_query = request.synthesis_query
    
    if not paper_ids:
        raise HTTPException(status_code=400, detail="Paper IDs required")
    
    if not synthesis_query:
        raise HTTPException(status_code=400, detail="Synthesis query is required")
    
    try:
        result = await synthesize_across_papers(paper_ids, papers_info, synthesis_query)
        return result
        
    except Exception as e:
        print(f"[ERROR] Synthesize papers failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
=======
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
# Save paper to user history
# -----------------------
@app.post("/api/user/save-paper")
async def save_paper(request: SavePaperRequest, decoded=Depends(verify_token)):
    user_id = decoded['uid']
    paper = request.paper
    try:
        existing = await db.user_papers.find_one({
            "user_id": user_id,
            "paper.url": paper.get('url')
        })
        if existing:
            return {"success": True, "message": "Paper already in history"}
        
        await db.user_papers.insert_one({
            "user_id": user_id,
            "paper": paper,
            "saved_at": datetime.now(timezone.utc).isoformat()
        })
        return {"success": True, "message": "Paper saved successfully"}
    except Exception as e:
        print(f"[ERROR] Save-paper failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
# Get user saved papers
# -----------------------
@app.get("/api/user/papers")
async def get_user_papers(decoded=Depends(verify_token)):
    user_id = decoded['uid']
    try:
        papers = await db.user_papers.find({"user_id": user_id}).sort("saved_at", -1).to_list(length=100)
        for paper in papers:
            paper['_id'] = str(paper['_id'])
        return {"papers": papers}
    except Exception as e:
        print(f"[ERROR] Get-user-papers failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
# Get user search history
# -----------------------
@app.get("/api/user/search-history")
async def get_search_history(decoded=Depends(verify_token)):
    user_id = decoded['uid']
    try:
        searches = await db.searches.find({"user_id": user_id}).sort("timestamp", -1).limit(20).to_list(length=20)
        for search in searches:
            search['_id'] = str(search['_id'])
        return {"searches": searches}
    except Exception as e:
        print(f"[ERROR] Get-search-history failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
