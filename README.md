# PaperLens AI Research Assistant

> An intelligent research assistant that helps you search, analyze, and synthesize academic papers using RAG (Retrieval-Augmented Generation) technology.

[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-61DAFB?style=flat&logo=react&logoColor=black)](https://reactjs.org/)
[![MongoDB](https://img.shields.io/badge/MongoDB-47A248?style=flat&logo=mongodb&logoColor=white)](https://www.mongodb.com/)
[![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)

---

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [API Endpoints](#api-endpoints)
- [RAG Pipeline](#rag-pipeline)
- [Environment Variables](#environment-variables)
- [Project Structure](#project-structure)
- [Future Improvements](#future-improvements)
- [Contributing](#contributing)
- [License](#license)

---

## 🎯 Overview

PaperLens is an AI-powered research assistant that streamlines academic research workflows. It integrates multiple data sources (Semantic Scholar, arXiv, Unpaywall) to search research papers, processes PDFs using advanced NLP techniques, and enables intelligent question-answering through RAG technology powered by Google Gemini.

### Key Capabilities

- **Smart Search**: Query across multiple academic databases with intelligent ranking
- **PDF Processing**: Automatic extraction and vectorization of research papers
- **RAG-Powered Q&A**: Ask questions and get grounded answers with citations and confidence scores
- **Multi-Paper Comparison**: Compare and synthesize insights across multiple research papers
- **Project Chatbot**: AI assistant scoped to research-related queries
- **User History**: Track searches, saved papers, and Q&A interactions

---

## ✨ Features

### 🔍 Search & Discovery
- Multi-source search (Semantic Scholar, arXiv, Unpaywall)
- Intelligent paper ranking based on relevance
- Rich metadata display (authors, citations, year, abstract)

### 📄 Paper Analysis
- Automatic PDF fetching with multiple fallback sources
- Text extraction and chunking for efficient retrieval
- Vector embeddings using `all-mpnet-base-v2`

### 💬 Intelligent Q&A
- Context-aware answers grounded in paper content
- Confidence scoring (0-100) with source attribution
- Citation support for verifiable responses
- Fallback to metadata when full text unavailable

### 🔬 Research Tools
- Side-by-side paper comparison with structured analysis
- Multi-paper synthesis for literature reviews
- Save papers and maintain research history
- Dark mode support for comfortable reading

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Frontend (React SPA)                      │
│  ┌──────────┬──────────┬──────────┬─────────────────────┐  │
│  │Dashboard │ SearchBar│ PaperCard│    ChatModal        │  │
│  └──────────┴──────────┴──────────┴─────────────────────┘  │
│                          │                                   │
│                    api.js (HTTP Client)                      │
└──────────────────────────┼───────────────────────────────────┘
                           │
                  ┌────────▼────────┐
                  │   FastAPI       │
                  │   Backend       │
                  └────────┬────────┘
                           │
        ┏━━━━━━━━━━━━━━━━━┻━━━━━━━━━━━━━━━━━┓
        ┃                                     ┃
   ┌────▼─────┐                      ┌───────▼────────┐
   │  RAG     │                      │   External     │
   │ Pipeline │                      │   Services     │
   ├──────────┤                      ├────────────────┤
   │ Fetch    │◄─────────────────────┤ Semantic       │
   │ Embed    │                      │ Scholar        │
   │ Retrieve │                      │ arXiv          │
   │ Generate │                      │ Unpaywall      │
   └────┬─────┘                      └────────────────┘
        │
   ┌────▼─────┐      ┌──────────┐
   │  Vector  │      │ MongoDB  │
   │  Store   │      ├──────────┤
   │(In-Mem)  │      │ searches │
   └──────────┘      │ qa_history│
                     │ user_papers│
                     │ comparisons│
                     └──────────┘
```

### Data Flow

1. **Search Flow**: User query → Backend searches Semantic Scholar/arXiv → Ranked results → Frontend display
2. **Paper Processing**: PDF URL → Fetch PDF → Extract text → Chunk → Embed → Vector store
3. **Q&A Flow**: Question → Retrieve relevant chunks → Generate answer with Gemini → Return with citations
4. **Compare Flow**: Select papers → Fetch all → Retrieve from each → Synthesize comparison → Structured output

---

## 🛠️ Tech Stack

### Frontend
- **Framework**: React 18 with Vite
- **Routing**: React Router v6
- **Authentication**: Firebase Auth (email/password)
- **Styling**: Custom CSS modules
- **HTTP Client**: Fetch API with custom service layer

### Backend
- **Framework**: FastAPI (Python 3.9+)
- **LLM**: Google Gemini 1.5 (`google-generativeai`)
- **Embeddings**: Sentence Transformers (`all-mpnet-base-v2`)
- **PDF Processing**: PyPDF2
- **Database**: MongoDB (Motor async driver)
- **Authentication**: Firebase Admin SDK
- **HTTP**: httpx/requests

### Data Sources
- **Semantic Scholar API**: Primary source for academic papers
- **arXiv API**: Physics, CS, and math papers
- **Unpaywall API**: Open access paper discovery

---

## 🚀 Getting Started

### Prerequisites

- Python 3.9+
- Node.js 16+
- MongoDB (local or cloud)
- Firebase project (for authentication)
- Google Gemini API key

### Backend Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/paperlens.git
   cd paperlens/backend
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your credentials
   ```

5. **Run the server**
   ```bash
   uvicorn main:app --reload --port 8000
   ```

### Frontend Setup

1. **Navigate to frontend directory**
   ```bash
   cd ../frontend
   ```

2. **Install dependencies**
   ```bash
   npm install
   ```

3. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with backend URL and Firebase config
   ```

4. **Run development server**
   ```bash
   npm run dev
   ```

5. **Access the application**
   - Frontend: `http://localhost:3000`
   - Backend API: `http://localhost:8000`
   - API Docs: `http://localhost:8000/docs`

---

## 📡 API Endpoints

### Health & Status
- `GET /api/health` - Health check

### Search & Discovery
- `POST /api/search` - Search papers across data sources
  ```json
  { "query": "machine learning transformers" }
  ```

### Paper Processing
- `POST /api/fetch-paper-enhanced` - Fetch and vectorize paper
  ```json
  {
    "pdf_url": "https://...",
    "paper_title": "Title",
    "paper_info": { "authors": [...], "year": 2024, ... }
  }
  ```

### Question Answering
- `POST /api/ask-question-enhanced` - RAG-powered Q&A
  ```json
  {
    "pdf_url": "https://...",
    "question": "What is the main contribution?",
    "paper_info": { ... }
  }
  ```

### Analysis Tools
- `POST /api/compare-papers` - Compare multiple papers
- `POST /api/synthesize-papers` - Synthesize insights across papers

### User Management
- `POST /api/user/save-paper` - Save paper to user library
- `GET /api/user/papers` - Get saved papers
- `GET /api/user/search-history` - Get search history

### Chatbot
- `POST /api/chatbot` - Project-scoped AI assistant
  ```json
  { "message": "How does RAG work?" }
  ```

---

## 🧠 RAG Pipeline

### Vector Store Architecture

The enhanced RAG pipeline uses an in-memory vector store with the following components:

1. **Text Chunking**: Papers are split into ~500-token chunks with 50-token overlap
2. **Embedding**: Each chunk is embedded using `sentence-transformers/all-mpnet-base-v2` (768-dim)
3. **Retrieval**: Cosine similarity search returns top-k most relevant chunks
4. **Generation**: Google Gemini generates answers grounded in retrieved context

### Source Priority

To maximize full-text access, the system tries sources in this order:

1. **Direct PDF URL** (from search results)
2. **Semantic Scholar** (by DOI or S2 URL)
3. **arXiv** (by arXiv ID or title/author search)
4. **Unpaywall** (open access by DOI)
5. **Metadata fallback** (title + abstract only)

### Confidence Scoring

Answers include confidence scores (0-100) based on:
- Source type weight (PDF > metadata)
- Retrieval similarity scores
- Answer/question length ratio
- Number of chunks used

**Confidence Labels**:
- **90-100**: Very High (direct PDF source, strong relevance)
- **70-89**: High (good PDF coverage)
- **50-69**: Medium (limited source or metadata-based)
- **0-49**: Low (general knowledge fallback)

---

## 🔐 Environment Variables

### Backend (`.env`)

```bash
# Google Gemini
GOOGLE_GEMINI_API_KEY=your_gemini_api_key

# MongoDB
MONGO_URL=mongodb://localhost:27017/
DATABASE_NAME=research_assistant

# Firebase (for token verification)
FIREBASE_PROJECT_ID=your_firebase_project_id

# CORS
FRONTEND_URL=http://localhost:3000
```

### Frontend (`.env`)

```bash
# Backend API
VITE_BACKEND_URL=http://localhost:8000

# Firebase Configuration
VITE_FIREBASE_API_KEY=your_api_key
VITE_FIREBASE_AUTH_DOMAIN=your_auth_domain
VITE_FIREBASE_PROJECT_ID=your_project_id
VITE_FIREBASE_STORAGE_BUCKET=your_storage_bucket
VITE_FIREBASE_MESSAGING_SENDER_ID=your_sender_id
VITE_FIREBASE_APP_ID=your_app_id
```

---

## 📁 Project Structure

```
paperlens/
├── backend/
│   ├── main.py                      # FastAPI application
│   ├── enhanced_rag_service.py      # Enhanced RAG implementation
│   ├── rag_service.py               # Legacy RAG service
│   ├── multi_paper_comparison.py    # Multi-paper analysis
│   ├── rank_papers.py               # Search ranking logic
│   ├── auth/
│   │   └── firebase_auth.py         # Authentication middleware
│   ├── requirements.txt
│   └── .env
│
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   │   ├── Landing.jsx
│   │   │   ├── Login.jsx
│   │   │   ├── Register.jsx
│   │   │   └── Dashboard.jsx        # Main application page
│   │   ├── components/
│   │   │   ├── SearchBar.jsx
│   │   │   ├── PaperCard.jsx
│   │   │   ├── ChatModal.jsx        # Q&A interface
│   │   │   └── HistorySidebar.jsx
│   │   ├── services/
│   │   │   └── api.js               # API client
│   │   └── styles/                  # CSS modules
│   ├── package.json
│   └── .env
│
└── README.md
```

---

## 🚧 Current Limitations

- **Persistence**: Vector stores are in-memory only (reset on server restart)
- **PDF Extraction**: PyPDF2 may fail on image-heavy or complex PDFs
- **Scalability**: No vector database integration yet (FAISS/Chroma/Weaviate)
- **Rate Limits**: Limited handling for API rate limits on data sources

---

## 🔮 Future Improvements

### High Priority
- [ ] **Persistent Vector Storage**: Integrate FAISS/Chroma/PGVector for production
- [ ] **Alternative PDF Extractors**: Add pdfminer.six or pypdfium2 as fallbacks
- [ ] **Background Processing**: Prefetch and embed PDFs after search (reduce latency)
- [ ] **Streaming Responses**: Real-time token streaming for Q&A and chatbot

### Medium Priority
- [ ] **Advanced Retrieval**: Hybrid search (dense + sparse embeddings)
- [ ] **Multi-modal Support**: Extract and analyze figures/tables from PDFs
- [ ] **Citation Graph**: Visualize paper relationships and citation networks
- [ ] **Export Features**: Download comparisons and Q&A history as reports

### Low Priority
- [ ] **Collaborative Features**: Share papers and annotations with team members
- [ ] **Rate Limiting**: Per-user API quotas and audit logging
- [ ] **Analytics Dashboard**: Usage statistics and research insights

---

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request. For major changes, please open an issue first to discuss what you would like to change.

### Development Workflow

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 👥 Authors

- **Manikanta Vuppala** - *Initial work* - [YourGitHub](https://github.com/manivuppala)
- **Rohith Gande** - [YourGitHub](https://github.com/Rohith-gande)

---

## 🙏 Acknowledgments

- Semantic Scholar for providing comprehensive academic search API
- Google for the powerful Gemini LLM
- Sentence Transformers for excellent embedding models
- The open-source community for amazing tools and libraries

---

**Built with ❤️ for researchers and academics**
