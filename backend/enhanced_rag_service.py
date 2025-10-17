"""
Enhanced RAG Service with Source Priority Pipeline
Implements: Semantic Scholar PDF → arXiv PDF → Metadata → Gemini fallback
Supports: Multi-paper comparison, confidence scoring, inline citations
"""

import os
import io
import requests
import PyPDF2
import numpy as np
from sentence_transformers import SentenceTransformer
from typing import List, Dict, Optional, Tuple
import time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, parse_qs
from dotenv import load_dotenv
import google.generativeai as genai
import asyncio
import re
from arxiv_service import ArxivService, search_arxiv_for_paper
from confidence_scorer import ConfidenceScorer

load_dotenv()

# Initialize embedding model
embedding_model = SentenceTransformer('sentence-transformers/all-mpnet-base-v2')

# In-memory stores
vector_stores: Dict[str, "EnhancedVectorStore"] = {}  # paper_id -> VectorStore
paper_metadata: Dict[str, Dict] = {}  # paper_id -> metadata dict


class EnhancedVectorStore:
    """Enhanced vector store supporting multi-paper and source tracking"""

    def __init__(self, paper_id: str, paper_info: Dict = None):
        self.paper_id = paper_id
        self.paper_info = paper_info or {}
        self.chunks: List[str] = []
        self.embeddings = None  # numpy array
        self.chunk_metadata: List[Dict] = []  # Track source for each chunk
        self.source_type: Optional[str] = None  # semantic_scholar_pdf, arxiv_pdf, metadata, gemini_reasoning

    def add_documents(self, texts: List[str], source_type: str = 'unknown'):
        """Add text chunks with source tracking"""
        if not texts:
            return

        self.chunks.extend(texts)
        self.source_type = source_type

        # Create embeddings
        new_embeddings = embedding_model.encode(texts)
        new_embeddings = np.array(new_embeddings)
        if self.embeddings is None or len(self.embeddings) == 0:
            self.embeddings = new_embeddings
        else:
            self.embeddings = np.vstack([self.embeddings, new_embeddings])

        # Track metadata for each chunk
        for _ in texts:
            self.chunk_metadata.append({
                'source_type': source_type,
                'paper_id': self.paper_id,
                'paper_title': self.paper_info.get('title', ''),
                'authors': self.paper_info.get('authors', ''),
                'year': self.paper_info.get('year', '')
            })

    def similarity_search(self, query: str, k: int = 4) -> Tuple[List[str], List[float], List[Dict]]:
        """
        Find k most similar chunks to the query
        Returns: (chunks, similarity_scores, metadata)
        """
        if len(self.chunks) == 0 or self.embeddings is None or len(self.embeddings) == 0:
            return [], [], []

        query_embedding = embedding_model.encode([query])[0]
        query_embedding = np.array(query_embedding)

        # Compute cosine similarities
        # avoid division by zero
        emb_norms = np.linalg.norm(self.embeddings, axis=1)
        q_norm = np.linalg.norm(query_embedding)
        if q_norm == 0:
            return [], [], []

        similarities = np.dot(self.embeddings, query_embedding) / (emb_norms * q_norm + 1e-12)

        # Get top k indices (handle if fewer chunks than k)
        k = min(k, len(self.chunks))
        top_k_indices = np.argsort(similarities)[-k:][::-1]

        top_chunks = [self.chunks[int(i)] for i in top_k_indices]
        top_scores = [float(similarities[int(i)]) for i in top_k_indices]
        top_metadata = [self.chunk_metadata[int(i)] for i in top_k_indices]

        return top_chunks, top_scores, top_metadata


# ==================== PDF Processing ====================

def _is_pdf_bytes(data: Optional[bytes]) -> bool:
    try:
        return bool(data) and data[:4] == b'%PDF'
    except Exception:
        return False


def download_pdf_with_fallback(url: str, max_retries: int = 3) -> Optional[bytes]:
    """
    Download PDF with status code handling
    Handles: 200 (success), 202 (processing), 404 (not found)
    """
    for attempt in range(max_retries):
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (PaperLens/1.0)'
            }
            response = requests.get(url, timeout=60, allow_redirects=True, headers=headers, stream=True)

            if response.status_code == 200:
                # Check if it's actually a PDF
                content_type = response.headers.get('Content-Type', '')
                # Accept mislabelled PDFs by checking magic bytes
                raw_bytes = response.content if response.content else response.raw.read()
                if 'pdf' in content_type.lower() or url.lower().endswith('.pdf') or _is_pdf_bytes(raw_bytes):
                    return raw_bytes
                else:
                    print(f"[WARN] URL returned non-PDF content: {content_type}")
                    return None

            elif response.status_code == 202:
                # PDF is being generated, wait and retry
                wait_time = 5 * (attempt + 1)
                print(f"[INFO] PDF processing (202), waiting {wait_time}s before retry {attempt + 1}/{max_retries}")
                time.sleep(wait_time)
                continue

            elif response.status_code == 404:
                print(f"[WARN] PDF not found (404): {url}")
                return None

            else:
                print(f"[WARN] Unexpected status code {response.status_code} for {url}")
                return None

        except requests.exceptions.Timeout:
            print(f"[WARN] Timeout downloading PDF (attempt {attempt + 1})")
            if attempt < max_retries - 1:
                time.sleep(3)
        except Exception as e:
            print(f"[ERROR] Failed to download PDF (attempt {attempt + 1}): {e}")
            if attempt < max_retries - 1:
                time.sleep(3)

    return None
def resolve_pdf_url(url: str) -> Optional[str]:
    """Resolve common landing URLs to direct PDF URLs (arXiv, OpenReview, simple HTML crawl)."""
    try:
        u = (url or '').strip()
        if not u:
            return None
        if u.lower().endswith('.pdf'):
            return u

        # arXiv abs -> pdf
        if 'arxiv.org/abs/' in u:
            paper_id = u.split('arxiv.org/abs/')[1].split('#')[0].split('?')[0]
            return f"https://arxiv.org/pdf/{paper_id}.pdf"

        # arXiv /pdf without .pdf
        if 'arxiv.org/pdf/' in u and not u.lower().endswith('.pdf'):
            return u + '.pdf'

        # OpenReview forum -> pdf?id=
        if 'openreview.net/forum' in u and 'id=' in u:
            parsed = urlparse(u)
            q = parse_qs(parsed.query)
            pid = q.get('id', [None])[0]
            if pid:
                return f"https://openreview.net/pdf?id={pid}"

        # Follow redirects to a direct PDF
        try:
            r = requests.get(u, allow_redirects=True, timeout=25, stream=True)
            if r.status_code == 200 and 'pdf' in (r.headers.get('Content-Type') or '').lower():
                return r.url
        except Exception:
            pass

        # Simple HTML crawl for .pdf links
        try:
            r2 = requests.get(u, timeout=25)
            if r2.status_code == 200 and 'text/html' in (r2.headers.get('Content-Type') or '') and r2.text:
                pdf_links: list[str] = []

                class LinkParser(HTMLParser):
                    def handle_starttag(self, tag, attrs):
                        if tag.lower() == 'a':
                            href = dict(attrs).get('href', '')
                            if href and '.pdf' in href.lower():
                                pdf_links.append(href)

                parser = LinkParser()
                parser.feed(r2.text)

                for href in pdf_links:
                    candidate = urljoin(u, href)
                    try:
                        ok = requests.head(candidate, allow_redirects=True, timeout=15)
                        if 'pdf' in (ok.headers.get('Content-Type') or '').lower():
                            return candidate
                    except Exception:
                        continue
        except Exception:
            pass

        return None
    except Exception:
        return None



def extract_text_from_pdf(pdf_content: bytes) -> str:
    """Extract text from PDF bytes"""
    try:
        pdf_file = io.BytesIO(pdf_content)
        pdf_reader = PyPDF2.PdfReader(pdf_file)

        text = ""
        for page in pdf_reader.pages:
            try:
                page_text = page.extract_text()
            except Exception:
                page_text = None
            if page_text:
                text += page_text + "\n"

        return text.strip()
    except Exception as e:
        print(f"[ERROR] PDF text extraction failed: {e}")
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

        if chunk.strip():
            chunks.append(chunk.strip())

        start += (chunk_size - overlap)

    return chunks


# ==================== Source Priority Pipeline ====================

def fetch_semantic_scholar_pdf(paper_url: str, paper_id: str, external_ids: Optional[Dict] = None, title: str = '') -> Optional[str]:
    """
    Attempt to fetch PDF URL from Semantic Scholar
    Returns: PDF URL if available, None otherwise
    """
    try:
        # Extract paper ID from URL if needed
        if external_ids and external_ids.get('DOI'):
            s2_paper_id = external_ids['DOI']
            api_url = f"https://api.semanticscholar.org/graph/v1/paper/DOI:{s2_paper_id}"
        elif 'semanticscholar.org' in paper_url:
            # Example URL forms:
            # https://www.semanticscholar.org/paper/{slug}/{paper-id}
            # We'll attempt to call the API directly with the trailing slug/paper-id part
            parts = paper_url.rstrip('/').split('/')
            s2_paper_id = parts[-1]
        else:
            return None

        # Call Semantic Scholar API to get PDF link
        if 'api.semanticscholar.org/graph' not in locals():
            api_url = f"https://api.semanticscholar.org/graph/v1/paper/{s2_paper_id}"
        params = {'fields': 'openAccessPdf,externalIds'}

        response = requests.get(api_url, params=params, timeout=15)

        if response.status_code == 200:
            data = response.json()

            # Check for open access PDF
            open_access_pdf = data.get('openAccessPdf')
            if open_access_pdf and open_access_pdf.get('url'):
                print(f"[INFO] Found Semantic Scholar PDF: {open_access_pdf['url']}")
                return open_access_pdf['url']

        # As an extra attempt, search by title to get openAccessPdf
        if not external_ids and title:
            try:
                q = title.strip()
                api_search = "https://api.semanticscholar.org/graph/v1/paper/search"
                params = { 'query': q, 'fields': 'openAccessPdf,externalIds', 'limit': 1 }
                resp = requests.get(api_search, params=params, timeout=15)
                if resp.status_code == 200:
                    data = resp.json()
                    hits = data.get('data') or []
                    if hits:
                        hit = hits[0]
                        oapdf = (hit.get('openAccessPdf') or {}).get('url')
                        if oapdf:
                            print(f"[INFO] Found S2 PDF via search: {oapdf}")
                            return oapdf
            except Exception as e:
                print(f"[WARN] S2 search by title failed: {e}")
        return None

    except Exception as e:
        print(f"[ERROR] Failed to fetch S2 PDF URL: {e}")
        return None


def process_paper_with_source_priority(paper_info: Dict, paper_id: str) -> Tuple[EnhancedVectorStore, str]:
    """
    Process paper using source priority pipeline:
    1. Semantic Scholar PDF
    2. arXiv PDF
    3. Metadata only
    4. (Gemini fallback handled in question answering)

    Returns: (vector_store, source_type)
    """

    title = paper_info.get('title', '')
    authors = paper_info.get('authors', '')
    abstract = paper_info.get('abstract', '')
    paper_url = paper_info.get('url', '')

    print(f"[INFO] Processing paper: {title}")

    vector_store = EnhancedVectorStore(paper_id, paper_info)

    # ========== PRIORITY 0: Resolve direct PDF from provided URL ==========
    resolved_from_url = resolve_pdf_url(paper_url)
    direct_pdf = paper_info.get('pdf_url') or resolved_from_url
    if direct_pdf:
        pdf_content = download_pdf_with_fallback(direct_pdf)
        if pdf_content:
            text = extract_text_from_pdf(pdf_content)
            if text and len(text) > 500:
                chunks = split_text_into_chunks(text)
                if chunks:
                    vector_store.add_documents(chunks, source_type='semantic_scholar_pdf')
                    vector_stores[paper_id] = vector_store
                    store_paper_metadata(paper_id, paper_info)
                    return vector_store, 'semantic_scholar_pdf'

    # ========== PRIORITY 1: Semantic Scholar PDF ==========
    print("[STEP 1] Trying Semantic Scholar PDF...")
    s2_pdf_url = fetch_semantic_scholar_pdf(paper_url, paper_id, paper_info.get('externalIds') or paper_info.get('external_ids'), title)

    if s2_pdf_url:
        pdf_content = download_pdf_with_fallback(s2_pdf_url)
        if pdf_content:
            text = extract_text_from_pdf(pdf_content)
            if text and len(text) > 500:  # Meaningful text extracted
                chunks = split_text_into_chunks(text)
                if chunks:
                    vector_store.add_documents(chunks, source_type='semantic_scholar_pdf')
                    print(f"[SUCCESS] Processed S2 PDF: {len(chunks)} chunks")
                    # store
                    vector_stores[paper_id] = vector_store
                    store_paper_metadata(paper_id, paper_info)
                    return vector_store, 'semantic_scholar_pdf'

    print("[INFO] Semantic Scholar PDF not available or failed")

    # ========== PRIORITY 2: arXiv PDF ==========
    print("[STEP 2] Trying arXiv PDF...")
    try:
        arxiv_paper = search_arxiv_for_paper(title, authors)
    except Exception as e:
        print(f"[WARN] arXiv search failed: {e}")
        arxiv_paper = None

    # If externalIds contains arXiv ID, prefer it
    if not arxiv_paper:
        ex = paper_info.get('externalIds') or paper_info.get('external_ids') or {}
        arxiv_id = ex.get('ArXiv') or ex.get('ARXIV') or ex.get('arxiv')
        if arxiv_id:
            arxiv_pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf"
            arxiv_paper = {'pdf_url': arxiv_pdf_url}

    if arxiv_paper and arxiv_paper.get('pdf_url'):
        arxiv_pdf_url = arxiv_paper['pdf_url']
        pdf_content = ArxivService.download_pdf(arxiv_pdf_url)

        if pdf_content:
            text = extract_text_from_pdf(pdf_content)
            if text and len(text) > 500:
                chunks = split_text_into_chunks(text)
                if chunks:
                    # merge metadata if arxiv returned more info
                    merged_info = paper_info.copy()
                    merged_info.update(arxiv_paper)
                    vector_store.paper_info = merged_info
                    vector_store.add_documents(chunks, source_type='arxiv_pdf')
                    print(f"[SUCCESS] Processed arXiv PDF: {len(chunks)} chunks")
                    vector_stores[paper_id] = vector_store
                    store_paper_metadata(paper_id, vector_store.paper_info)
                    return vector_store, 'arxiv_pdf'

    print("[INFO] arXiv PDF not available or failed")

    # ========== PRIORITY 3: Unpaywall DOI PDF ==========
    print("[STEP 3] Trying Unpaywall via DOI...")
    doi = (paper_info.get('externalIds') or {}).get('DOI') or (paper_info.get('external_ids') or {}).get('DOI')
    if doi:
        try:
            upw = requests.get(f"https://api.unpaywall.org/v2/{doi}", params={"email": "openaccess@paperlens.local"}, timeout=15)
            if upw.status_code == 200:
                data = upw.json()
                best_oa = data.get('best_oa_location') or {}
                pdf_url = best_oa.get('url_for_pdf') or best_oa.get('url')
                if pdf_url:
                    pdf_content = download_pdf_with_fallback(pdf_url)
                    if pdf_content:
                        text = extract_text_from_pdf(pdf_content)
                        if text and len(text) > 500:
                            chunks = split_text_into_chunks(text)
                            if chunks:
                                vector_store.add_documents(chunks, source_type='unpaywall_pdf')
                                vector_stores[paper_id] = vector_store
                                store_paper_metadata(paper_id, paper_info)
                                print("[SUCCESS] Processed Unpaywall PDF")
                                return vector_store, 'semantic_scholar_pdf'
        except Exception as e:
            print(f"[WARN] Unpaywall lookup failed: {e}")

    # ========== PRIORITY 4: Metadata Only ==========
    print("[STEP 4] Using metadata only (title + abstract)")

    metadata_text = f"Title: {title}\n\nAbstract: {abstract}\n\nAuthors: {authors}"

    if abstract:
        # Create chunks from metadata
        chunks = [metadata_text]
        vector_store.add_documents(chunks, source_type='metadata')
        vector_stores[paper_id] = vector_store
        store_paper_metadata(paper_id, paper_info)
        print("[SUCCESS] Using metadata only")
        return vector_store, 'metadata'

    print("[WARN] Insufficient metadata")
    # store empty store so system knows paper exists but no content
    vector_stores[paper_id] = vector_store
    store_paper_metadata(paper_id, paper_info)
    return vector_store, 'no_source'


# ==================== Q&A with Inline Citations ====================

def extract_citation_info(paper_info: Dict) -> str:
    """Extract citation string: (Author et al., Year)"""
    authors = paper_info.get('authors', '')
    year = paper_info.get('year', '')

    if not authors:
        return f"({year})" if year else ""

    # Split by common delimiters (assumes "A B, C D, E F" or "A B; C D")
    author_list = re.split(r',\s*|;\s*', authors)
    first_author = author_list[0].strip()

    # Extract last name (try to handle "Last, First" or "First Last")
    if ',' in first_author:
        # "Last, First"
        last_name = first_author.split(',')[0].strip()
    else:
        name_parts = first_author.split()
        last_name = name_parts[-1] if name_parts else first_author

    # Format citation
    if len(author_list) > 1:
        citation = f"({last_name} et al., {year})" if year else f"({last_name} et al.)"
    else:
        citation = f"({last_name}, {year})" if year else f"({last_name})"

    return citation


async def answer_question_with_enhanced_rag(
    paper_id: str,
    question: str,
    paper_info: Dict = None
) -> Dict:
    """
    Answer question using enhanced RAG with confidence scoring and citations

    Returns:
        {
            'answer': str,
            'confidence': int (0-100),
            'source_type': str,
            'sources_used': List[str],
            'disclaimer': str (optional)
        }
    """
    try:
        # Get vector store
        vector_store = vector_stores.get(paper_id)

        if not vector_store:
            return {
                'answer': "Error: Paper not found. Please fetch the paper first.",
                'confidence': 0,
                'source_type': 'error',
                'sources_used': [],
                'disclaimer': 'Paper data not available in system.'
            }

        source_type = vector_store.source_type or 'no_source'

        # Retrieve relevant chunks
        chunks, scores, metadata = vector_store.similarity_search(question, k=4)

        # Get citation info
        citation = ""
        if paper_info:
            citation = extract_citation_info(paper_info)
        elif vector_store.paper_info:
            citation = extract_citation_info(vector_store.paper_info)

        # Prepare Gemini API
        api_key = os.getenv('GOOGLE_GEMINI_API_KEY')
        if not api_key:
            return {
                'answer': "Error: GOOGLE_GEMINI_API_KEY not configured",
                'confidence': 0,
                'source_type': 'error',
                'sources_used': []
            }
        genai.configure(api_key=api_key)

        # Helper to call Gemini safely
        async def call_gemini(prompt: str) -> str:
            try:
                # Create model instance without unsupported kwargs
                model = genai.GenerativeModel("gemini-2.0-flash-exp")
                # Generate content in a thread to avoid blocking
                response = await asyncio.to_thread(model.generate_content, prompt)
                # response may have .text
                return getattr(response, "text", str(response))
            except Exception as e:
                print(f"[ERROR] Gemini call failed: {e}")
                raise

        # ========== Handle based on source type ==========
        if source_type in ['semantic_scholar_pdf', 'arxiv_pdf']:
            # PDF available: Use RAG with high confidence
            if not chunks:
                confidence = 20
                answer = "I couldn't find relevant information in the paper to answer this question. The paper may not discuss this topic."
            else:
                context = "\n\n".join(chunks)

                prompt = f"""You are PaperLens, an AI research assistant.
Use the provided CONTEXT (excerpts from the paper) to answer the user's question precisely.

CONTEXT:
{context}

QUESTION:
{question}

INSTRUCTIONS:
- Answer only from the CONTEXT above.
- When referencing the paper, include this citation: {citation}
- If the CONTEXT doesn't fully answer the question, say so explicitly.
- Be concise and avoid hallucination.

Provide the answer below:
"""

                # Call Gemini
                try:
                    answer_text = await call_gemini(prompt)
                except Exception as e:
                    return {
                        'answer': f"Error generating answer via Gemini: {e}",
                        'confidence': 0,
                        'source_type': 'error',
                        'sources_used': []
                    }

                answer = answer_text.strip()

                # Calculate confidence
                confidence = ConfidenceScorer.calculate_confidence(
                    source_type=source_type,
                    retrieval_scores=scores,
                    answer_length=len(answer),
                    question_length=len(question),
                    chunks_used=len(chunks)
                )

        elif source_type == 'metadata':
            # Metadata fallback with clear disclaimer
            if not chunks:
                confidence = 15
                answer = "I only have limited metadata (title and abstract) for this paper. I cannot answer specific questions without the full text."
            else:
                context = chunks[0] if chunks else ""

                prompt = f"""You are PaperLens. Use the following PAPER METADATA (title + abstract) to answer the question if possible.

PAPER METADATA:
{context}

QUESTION:
{question}

INSTRUCTIONS:
- Answer only if metadata contains enough evidence.
- Include citation {citation} when referencing the paper.
- Mark any speculative statement as "(based on abstract only)".
- If insufficient, say you need the full text.

Provide the answer below:
"""

                try:
                    answer_text = await call_gemini(prompt)
                except Exception as e:
                    return {
                        'answer': f"Error generating answer via Gemini: {e}",
                        'confidence': 0,
                        'source_type': 'error',
                        'sources_used': []
                    }

                answer = (answer_text.strip()
                          + "\n\n(Note: Answer based on abstract/metadata only - full paper text not available)")

                confidence = ConfidenceScorer.calculate_confidence(
                    source_type='metadata',
                    retrieval_scores=scores if scores else None,
                    answer_length=len(answer),
                    question_length=len(question),
                    chunks_used=len(chunks)
                )

        else:
            # General knowledge fallback with disclaimer
            paper_title = vector_store.paper_info.get('title', 'Unknown Paper')

            prompt = f"""You are PaperLens, an AI research assistant.

The user asks about the paper titled: "{paper_title}"
QUESTION:
{question}

You do not have access to the paper's content. Provide the best answer you can based on general academic knowledge and common research practices.
Be explicit that this answer is based on general knowledge, not the specific paper.

Provide the answer below:
"""

            try:
                answer_text = await call_gemini(prompt)
            except Exception as e:
                return {
                    'answer': f"Error generating answer via Gemini: {e}",
                    'confidence': 0,
                    'source_type': 'error',
                    'sources_used': []
                }

            answer = (answer_text.strip()
                      + "\n\n⚠️ This answer is generated based on general academic knowledge using Gemini reasoning, as no direct paper data was available.")

            confidence = ConfidenceScorer.calculate_confidence(
                source_type='gemini_reasoning',
                retrieval_scores=None,
                answer_length=len(answer),
                question_length=len(question),
                chunks_used=0
            )
            source_type = 'gemini_reasoning'

        # Prepare response
        result = {
            'answer': answer,
            'confidence': int(confidence) if isinstance(confidence, (int, float)) else 0,
            'confidence_label': ConfidenceScorer.get_confidence_label(confidence),
            'source_type': source_type,
            'sources_used': [source_type],
            'citation': citation
        }

        # Add disclaimer if needed
        if ConfidenceScorer.should_show_disclaimer(confidence, source_type):
            if source_type == 'gemini_reasoning':
                result['disclaimer'] = 'Answer based on general knowledge only - paper content not available'
            elif confidence < 40:
                result['disclaimer'] = 'Low confidence - limited information available'

        return result

    except Exception as e:
        print(f"[ERROR] Enhanced RAG failed: {e}")
        import traceback
        traceback.print_exc()
        return {
            'answer': f"Error generating answer: {str(e)}",
            'confidence': 0,
            'source_type': 'error',
            'sources_used': []
        }


# ==================== Helper Functions ====================

def get_paper_id_from_url(url: str) -> str:
    """Generate consistent paper ID from URL"""
    return str(abs(hash(url)))


def store_paper_metadata(paper_id: str, paper_info: Dict):
    """Store paper metadata globally"""
    paper_metadata[paper_id] = paper_info


def get_paper_metadata(paper_id: str) -> Optional[Dict]:
    """Retrieve stored paper metadata"""
    return paper_metadata.get(paper_id)
