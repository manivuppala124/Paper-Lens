import asyncio
import httpx
import os
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

from routes.protected import router as protected_router
from auth.firebase_auth import verify_token
from rank_papers import rank_papers
from rag_service import process_pdf_and_create_vectorstore, answer_question_with_rag, get_paper_id_from_url

from enhanced_rag_service import (
    process_paper_with_source_priority,
    answer_question_with_enhanced_rag,
    get_paper_id_from_url as get_enhanced_paper_id,
    store_paper_metadata,
    get_paper_metadata,
    vector_stores as enhanced_vector_stores
)
from multi_paper_comparison import compare_multiple_papers, synthesize_across_papers
import google.generativeai as genai

load_dotenv()

app = FastAPI()

# -----------------------
# MongoDB Setup
# -----------------------
MONGO_URL = os.getenv('MONGO_URL', 'mongodb://localhost:27017/')
DATABASE_NAME = os.getenv('DATABASE_NAME', 'research_assistant')
client = AsyncIOMotorClient(MONGO_URL)
db = client[DATABASE_NAME]

# -----------------------
# CORS
# -----------------------
origins = [os.getenv('FRONTEND_URL', 'http://localhost:3000'), os.getenv('VITE_FRONTEND_URL', '')]
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o for o in origins if o],
    allow_origin_regex=".*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -----------------------
# Include protected routes
# -----------------------
app.include_router(protected_router)

# -----------------------
# Request Models
# -----------------------
class SearchRequest(BaseModel):
    query: str

class FetchPaperRequest(BaseModel):
    pdf_url: str
    paper_title: str
    paper_info: Optional[dict] = None

class QuestionRequest(BaseModel):
    pdf_url: str
    question: str

class SavePaperRequest(BaseModel):
    paper: dict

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

class ChatbotRequest(BaseModel):
    message: str

# -----------------------
# Async fetch papers
# -----------------------
async def fetch_papers(query: str, retries=5, delay=5):
    """Async fetch papers from Semantic Scholar with retries"""
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "fields": "title,abstract,authors,url,year",
        "limit": 20,
    }

    async with httpx.AsyncClient(timeout=30) as client:
        for attempt in range(retries):
            try:
                response = await client.get(url, params=params)
                if response.status_code == 200:
                    data = response.json()
                    papers = [
                        {
                            "title": p.get("title"),
                            "abstract": p.get("abstract"),
                            "authors": ", ".join([a["name"] for a in p.get("authors", [])]),
                            "year": p.get("year"),
                            "url": p.get("url"),
                            "pdf_url": p.get("openAccessPdf", {}).get("url"),
                            "citation_count": p.get("citationCount", 0),
                            "venue": p.get("venue"),
                            "external_ids": p.get("externalIds", {}),
                            "publication_types": p.get("publicationTypes", []),
                            "open_access": bool(p.get("openAccessPdf"))
                        }
                        for p in data.get("data", [])
                    ]
                    print(f"[DEBUG] Fetched {len(papers)} papers for query: '{query}'")
                    return papers
                elif response.status_code == 429:
                    print(f"[WARN] Rate limited. Retrying in {delay}s...")
                    await asyncio.sleep(delay)
                    delay *= 2
                else:
                    raise Exception(f"Semantic Scholar API error: {response.status_code}")
            except Exception as e:
                print(f"[ERROR] Fetch attempt {attempt + 1} failed: {e}")
                await asyncio.sleep(delay)
                delay *= 2

    raise Exception("Failed to fetch papers after retries")

# -----------------------
# Health Check
# -----------------------
@app.get("/api/health")
async def health_check():
    return {"status": "healthy"}

# -----------------------
# Search Papers
# -----------------------
@app.post("/api/search")
async def search_papers(request: SearchRequest, decoded=Depends(verify_token)):
    query = request.query
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    try:
        papers = await fetch_papers(query)
        ranked_papers = rank_papers(query, papers, top_k=10)
        user_id = decoded['uid']
        await db.searches.insert_one({
            "user_id": user_id,
            "query": query,
            "results": ranked_papers,
            "timestamp": datetime.now(timezone.utc).isoformat()
        })
        return {"results": ranked_papers}
    except Exception as e:
        print(f"[ERROR] Search failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
# Legacy fetch paper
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
        return {"success": True, "paper_id": paper_id, "message": "Paper processed successfully"}
    except Exception as e:
        print(f"[ERROR] Fetch-paper failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
# Enhanced fetch paper
# -----------------------
@app.post("/api/fetch-paper-enhanced")
async def fetch_paper_enhanced(request: FetchPaperRequest, decoded=Depends(verify_token)):
    pdf_url = request.pdf_url
    paper_title = request.paper_title
    incoming_info = request.paper_info or {}
    if not pdf_url:
        raise HTTPException(status_code=400, detail="PDF URL is required")

    try:
        paper_id = get_enhanced_paper_id(pdf_url)
        # Merge incoming paper_info (from frontend) with required fields
        paper_info = {
            'url': pdf_url,
            'title': paper_title,
            'authors': incoming_info.get('authors', ''),
            'year': incoming_info.get('year', ''),
            'abstract': incoming_info.get('abstract', '')
        }
        vector_store, source_type = process_paper_with_source_priority(paper_info, paper_id)
        enhanced_vector_stores[paper_id] = vector_store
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
# Ask question (legacy)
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
# Ask question enhanced
# -----------------------
@app.post("/api/ask-question-enhanced")
async def ask_question_enhanced(request: EnhancedQuestionRequest, decoded=Depends(verify_token)):
    pdf_url = request.pdf_url
    question = request.question
    paper_info = request.paper_info
    if not pdf_url or not question:
        raise HTTPException(status_code=400, detail="PDF URL and question are required")

    try:
        paper_id = get_enhanced_paper_id(pdf_url)
        if not paper_info:
            paper_info = get_paper_metadata(paper_id)
        result = await answer_question_with_enhanced_rag(paper_id, question, paper_info)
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
# Compare multiple papers
# -----------------------
@app.post("/api/compare-papers")
async def compare_papers(request: ComparisonRequest, decoded=Depends(verify_token)):
    # Derive paper_ids from provided papers_info URLs to match internal vector store keys
    derived_ids = []
    if request.papers_info:
        for info in request.papers_info:
            url = info.get('url')
            if url:
                derived_ids.append(get_enhanced_paper_id(url))
    # Fallback to provided IDs if no papers_info
    paper_ids = derived_ids if len(derived_ids) >= 2 else (request.paper_ids or [])
    if not paper_ids or len(paper_ids) < 2:
        raise HTTPException(status_code=400, detail="At least 2 papers required for comparison")
    if not request.comparison_query:
        raise HTTPException(status_code=400, detail="Comparison query is required")
    try:
        result = await compare_multiple_papers(paper_ids, request.papers_info, request.comparison_query)
        user_id = decoded['uid']
        await db.comparisons.insert_one({
            "user_id": user_id,
            "paper_ids": paper_ids,
            "comparison_query": request.comparison_query,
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
# Synthesize multiple papers
# -----------------------
@app.post("/api/synthesize-papers")
async def synthesize_papers(request: SynthesisRequest, decoded=Depends(verify_token)):
    if not request.paper_ids:
        raise HTTPException(status_code=400, detail="Paper IDs required")
    if not request.synthesis_query:
        raise HTTPException(status_code=400, detail="Synthesis query is required")
    try:
        result = await synthesize_across_papers(request.paper_ids, request.papers_info, request.synthesis_query)
        return result
    except Exception as e:
        print(f"[ERROR] Synthesize papers failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
# Simple Project Chatbot
# -----------------------
@app.post("/api/chatbot")
async def chatbot(request: ChatbotRequest, decoded=Depends(verify_token)):
    """Chatbot constrained to project-related topics (PaperLens usage, features, troubleshooting)."""
    try:
        api_key = os.getenv('GOOGLE_GEMINI_API_KEY')
        if not api_key:
            raise HTTPException(status_code=500, detail="GOOGLE_GEMINI_API_KEY not configured")
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash-exp")
        system = (
            "You are PaperLens Assistant for the Paper-Lens-AI-Research-Assistant project. "
            "Only answer questions about: using the app (search, ask question, compare, chatbot), "
            "troubleshooting, setup, authentication, environment variables, and how features work. "
            "If asked about unrelated topics, politely decline with a brief note that you're limited to the project."
        )
        prompt = f"{system}\n\nUser: {request.message}\nAssistant:"
        response = await asyncio.to_thread(model.generate_content, prompt)
        return {"reply": getattr(response, 'text', str(response))}
    except HTTPException:
        raise
    except Exception as e:
        print(f"[ERROR] Chatbot failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
# Save paper
# -----------------------
@app.post("/api/user/save-paper")
async def save_paper(request: SavePaperRequest, decoded=Depends(verify_token)):
    user_id = decoded['uid']
    paper = request.paper
    try:
        existing = await db.user_papers.find_one({"user_id": user_id, "paper.url": paper.get('url')})
        if existing:
            return {"success": True, "message": "Paper already in history"}
        await db.user_papers.insert_one({"user_id": user_id, "paper": paper, "saved_at": datetime.now(timezone.utc).isoformat()})
        return {"success": True, "message": "Paper saved successfully"}
    except Exception as e:
        print(f"[ERROR] Save-paper failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# -----------------------
# Get user papers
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
