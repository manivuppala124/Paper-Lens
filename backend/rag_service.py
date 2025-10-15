import os
import io
import requests
import PyPDF2
import numpy as np
from sentence_transformers import SentenceTransformer
from typing import List, Dict, Optional
import uuid
from dotenv import load_dotenv
import google.generativeai as genai
import asyncio

load_dotenv()

# Initialize embedding model
embedding_model = SentenceTransformer('sentence-transformers/all-mpnet-base-v2')

# In-memory vector store (paper_id -> {chunks, embeddings})
vector_stores = {}

class VectorStore:
    """Simple in-memory vector store for paper chunks"""
    
    def __init__(self, paper_id: str):
        self.paper_id = paper_id
        self.chunks = []
        self.embeddings = []
    
    def add_documents(self, texts: List[str]):
        """Add text chunks and their embeddings to the store"""
        self.chunks.extend(texts)
        new_embeddings = embedding_model.encode(texts)
        if len(self.embeddings) == 0:
            self.embeddings = new_embeddings
        else:
            self.embeddings = np.vstack([self.embeddings, new_embeddings])
    
    def similarity_search(self, query: str, k: int = 4) -> List[str]:
        """Find k most similar chunks to the query"""
        if len(self.chunks) == 0:
            return []
        
        query_embedding = embedding_model.encode([query])[0]
        
        # Compute cosine similarities
        similarities = np.dot(self.embeddings, query_embedding) / (
            np.linalg.norm(self.embeddings, axis=1) * np.linalg.norm(query_embedding)
        )
        
        # Get top k indices
        top_k_indices = np.argsort(similarities)[-k:][::-1]
        
        return [self.chunks[i] for i in top_k_indices]

def download_pdf(url: str) -> Optional[bytes]:
    """Download PDF from URL"""
    try:
        response = requests.get(url, timeout=30)
        if response.status_code == 200:
            return response.content
        return None
    except Exception as e:
        print(f"Error downloading PDF: {e}")
        return None

def extract_text_from_pdf(pdf_content: bytes) -> str:
    """Extract text from PDF bytes"""
    try:
        pdf_file = io.BytesIO(pdf_content)
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        
        return text.strip()
    except Exception as e:
        print(f"Error extracting text from PDF: {e}")
        return ""

def split_text_into_chunks(text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
    """Split text into overlapping chunks"""
    if not text:
        return []
    
    chunks = []
    start = 0
    text_length = len(text)
    
    while start < text_length:
        end = start + chunk_size
        chunk = text[start:end]
        
        if chunk:
            chunks.append(chunk)
        
        start += (chunk_size - overlap)
    
    return chunks

def process_pdf_and_create_vectorstore(pdf_url: str, paper_id: str) -> bool:
    """Download PDF, extract text, and create vector store"""
    try:
        # Download PDF
        pdf_content = download_pdf(pdf_url)
        if not pdf_content:
            return False
        
        # Extract text
        text = extract_text_from_pdf(pdf_content)
        if not text:
            return False
        
        # Split into chunks
        chunks = split_text_into_chunks(text)
        if not chunks:
            return False
        
        # Create vector store
        vector_store = VectorStore(paper_id)
        vector_store.add_documents(chunks)
        
        # Store in memory
        vector_stores[paper_id] = vector_store
        
        return True
    except Exception as e:
        print(f"Error processing PDF: {e}")
        return False

async def answer_question_with_rag(paper_id: str, question: str) -> str:
    """Answer question using RAG with Gemini"""
    try:
        # Get vector store
        vector_store = vector_stores.get(paper_id)
        if not vector_store:
            return "Error: Paper not found. Please fetch the paper first."
        
        # Retrieve relevant chunks
        relevant_chunks = vector_store.similarity_search(question, k=4)
        
        if not relevant_chunks:
            return "Error: No relevant information found in the paper."
        
        # Create context from chunks
        context = "\n\n".join(relevant_chunks)
        
        # Create prompt
        prompt = f"""Based on the following excerpts from a research paper, please answer the question.

Context from the paper:
{context}

Question: {question}

Please provide a clear and concise answer based only on the information in the context above. If the context doesn't contain enough information to answer the question, please say so."""
        
        # Initialize Gemini API
        api_key = os.getenv('GOOGLE_GEMINI_API_KEY')
        if not api_key:
            return "Error: GOOGLE_GEMINI_API_KEY not configured"
        
        # Configure Gemini
        genai.configure(api_key=api_key)
        
        # Create model
        model = genai.GenerativeModel(
            model_name='gemini-2.0-flash-exp',
            system_instruction="You are a helpful research assistant that answers questions based on provided context from research papers."
        )
        
        # Generate response
        response = await asyncio.to_thread(
            model.generate_content,
            prompt
        )
        
        return response.text
        
    except Exception as e:
        print(f"Error in RAG pipeline: {e}")
        return f"Error generating answer: {str(e)}"

def get_paper_id_from_url(url: str) -> str:
    """Generate consistent paper ID from URL"""
    return str(hash(url))
