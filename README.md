# DocuMind — Simplifying stuff in just a few clicks -ft Ollama


<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9%2B-blue?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=white" alt="React">
  <img src="https://img.shields.io/badge/FastAPI-0.110-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/PDF.js-4.x-red?logo=adobeacrobatreader&logoColor=white" alt="PDF.js">
  <img src="https://img.shields.io/badge/ChromaDB-Vector%20DB-6B4FCF?logo=chromium&logoColor=white" alt="ChromaDB">
  <img src="https://img.shields.io/badge/License-MIT-green" alt="License">
</p>

<p align="center">
  <strong>An AI tutor that works with your PDFs.</strong><br>
  Upload textbooks, lecture notes, and academic papers. Select any passage to get explanations grounded in your own documents with page references.
</p>

---

## 🚀 Share With Friends — One Command

```bash
git clone https://github.com/AnkanBiswas514/DocuMind- DocuMind && cd DocuMind && python launch.py
```

**That's it.** The launcher handles everything: installs Node.js, Ollama, pulls the AI model, sets up Python venv, installs dependencies, starts all services, and opens the browser. First run ~2-3 min, subsequent runs ~10 sec.

---

## ✨ Features
  <img src="https://img.shields.io/badge/Python-3.11%2B-blue?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=white" alt="React">
  <img src="https://img.shields.io/badge/FastAPI-0.110-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/PDF.js-4.x-red?logo=adobeacrobatreader&logoColor=white" alt="PDF.js">
  <img src="https://img.shields.io/badge/ChromaDB-Vector%20DB-6B4FCF?logo=chromium&logoColor=white" alt="ChromaDB">
  <img src="https://img.shields.io/badge/License-MIT-green" alt="License">
</p>

<p align="center">
  <strong>An AI tutor that works with your PDFs.</strong><br>
  Upload textbooks, lecture notes, and academic papers. Select any passage to get explanations grounded in your own documents with page references.
</p>

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **📚 Multi-PDF Library** | Upload and manage multiple documents with page counts, progress tracking, and status badges |
| **📖 Split-Screen Workspace** | Read PDFs on the left, chat with AI tutor on the right — never lose your place |
| **🎯 Grounded Answers** | Every explanation cites exact page numbers from your document |
| **🖱️ Selection Toolbar** | Select text → Explain, Ask, Elaborate, Highlight, Note, Copy |
| **💬 Persistent Chat** | Conversation history per document with follow-up support |
| **🔍 Three Scopes** | Selection / Chapter / Document — control context breadth |
| **📊 Difficulty Levels** | Beginner / Intermediate / Advanced — tailored explanations |
| **🖍️ Highlights & Notes** | 4 colors (Important, Doubt, Understood, Revise) + optional notes |
| **🔍 Full-Text Search** | Search within documents with context snippets |
| **⌨️ Keyboard Shortcuts** | Power-user navigation without touching the mouse |

---

## 🏗 Architecture Overview

```mermaid
graph TB
    subgraph Frontend[Frontend - React 18 + Vite]
        A[Library View] --> B[Workspace]
        B --> C[PDFViewer]
        B --> D[TutorPanel]
        C --> E[PDF.js Renderer]
        C --> F[Text Layer]
        D --> G[Chat Interface]
        D --> H[Conversation History]
    end

    subgraph Backend[Backend - FastAPI + Python]
        I[API Routes] --> J[Document Service]
        I --> K[Chat Service]
        I --> L[Highlight Service]
        J --> M[PDF Processor]
        J --> N[Chunker]
        J --> O[Embeddings]
        K --> P[Retriever]
        K --> Q[LLM Provider]
        O --> R[ChromaDB]
        N --> R
        P --> R
    end

    F -->|Selection| G
    G -->|SSE Stream| K
    R -->|Vectors| P
```

---

## ✨ Key Features in Detail

### 📚 Document Management
- **Drag & drop upload** with real-time progress bars
- **Automatic text extraction** via PyMuPDF (handles complex layouts)
- **Scanned page detection** — flags pages without text layer
- **Reading progress** — remembers last page per document

### 🤖 AI Tutor
| Action | Description |
|--------|-------------|
| **Explain** | Concept identification, terminology, simple + technical explanations, equation breakdown, analogies, worked examples, comprehension check |
| **Ask** | Answer custom questions using selected text + context |
| **Elaborate** | Technical deep-dive: derivations, assumptions, edge cases, misconceptions |

### 🎯 Retrieval System
| Scope | Behavior |
|--------|----------|
| **Selection** | Selected passage + surrounding chunks |
| **Chapter** | All chunks sharing the same section heading |
| **Document** | Semantic search + conversation history |

### 🛡️ Grounding & Honesty
- **Grounded responses** cite page numbers inline: `[p. 42]`
- **Ungrounded responses** explicitly labeled: *"Not found in your material. This answer is general knowledge."*
- **No hallucinations** — if the document doesn't contain the answer, the AI admits it

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.11+**
- **Node.js 18+**
- **Ollama** (recommended for local LLM) or API keys for OpenAI/Anthropic/Gemini

---

## 🚀 Quick Start

### Option 1: One-Click Launch (Recommended)

**macOS / Linux:**
```bash
# Clone and enter project
git clone <repo-url> DocuMind
cd DocuMind

# Make launcher executable and run
chmod +x launch.command
./launch.command
```

**Windows:**
```cmd
REM Double-click launch.bat
REM OR right-click launch.ps1 → "Run with PowerShell"
launch.bat
```

**Cross-platform (Python):**
```bash
python launch.py
```

---

### Option 2: Manual Start (Development)

#### Terminal 1 — Backend
```bash
cd backend

# Create & activate virtual environment
python3 -m venv venv
source venv/bin/activate          # macOS/Linux
# venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your LLM settings (see Configuration below)

# Run server
uvicorn app.main:app --reload
```

#### Terminal 2 — Ollama (Local LLM)
```bash
# Start Ollama server
ollama serve

# In another terminal, pull model (first time only)
ollama pull llama3.1:8b
```

#### Terminal 3 — Frontend
```bash
cd frontend
npm install
npm run dev
```

---

### 4. Open the App

Open **http://localhost:5173** in your browser.

---

## ⚙️ Configuration

Edit `backend/.env` with your LLM provider:

```bash
# ============================
# OLLAMA (Local, Free, Private)
# ============================
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=llama3.1:8b

# ============================
# OPENAI (ChatGPT)
# ============================
# LLM_BASE_URL=https://api.openai.com/v1
# LLM_API_KEY=sk-your-openai-key
# LLM_MODEL=gpt-4o-mini

# ============================
# ANTHROPIC CLAUDE (via OpenAI-compatible proxy)
# ============================
# LLM_BASE_URL=https://api.anthropic.com/v1/
# LLM_API_KEY=sk-ant-your-key
# LLM_MODEL=claude-3-5-sonnet-20241022

# ============================
# GOOGLE GEMINI (OpenAI-compatible endpoint)
# ============================
# LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
# LLM_API_KEY=your-gemini-key
# LLM_MODEL=gemini-1.5-flash
```

### Other Settings
```bash
# Storage
STORAGE_DIR=./storage
MAX_UPLOAD_MB=200

# Retrieval
RETRIEVAL_TOP_K=6
RETRIEVAL_MIN_SCORE=0.3

# Database
DATABASE_URL=sqlite:///./storage/sqlite/documind.db

# ChromaDB
CHROMA_PERSIST_DIR=./storage/chroma
```

---

## 📖 User Guide

### 1. Upload Documents
- Drag & drop PDFs onto the drop zone, or click to browse
- Multiple files supported (max 200MB each)
- Progress bars show real-time upload progress

### 2. Open a Document
- Click a document card in the library
- Opens split-screen: PDF left, AI tutor right
- Last read page restored automatically

### 3. Select Text & Interact
1. **Select text** with mouse in the PDF viewer
2. **Floating toolbar appears** with actions:
   - 💡 **Explain** — Grounded explanation with citations
   - ❓ **Ask** — Type custom question about selection
   - 🔬 **Elaborate** — Technical deep-dive
   - 🖍️ **Highlight** — Save with color (Yellow/Blue/Green/Red) + note
   - 📝 **Note** — Add note to selection
   - 📋 **Copy** — Copy text to clipboard

### 4. AI Tutor Panel (Right Side)
| Feature | Description |
|---------|-------------|
| **Scope Selector** | Selection / Chapter / Document |
| **Difficulty** | Beginner / Intermediate / Advanced |
| **New Conversation** | Start fresh chat |
| **Citation Chips** | Click `[p. 42]` to jump to source page |
| **History Sidebar** | Past conversations for this document |

### 5. Highlights & Notes
- **4 Colors**: Yellow (Important), Blue (Doubt), Green (Understood), Red (Revise)
- **Notes**: Attach notes to highlights
- **Sidebar**: View all highlights grouped by color

### 6. Search Within Document
- Click 🔍 or press `/` to search
- Results show page number + context snippet
- Click result to jump to page

---

## ⌨️ Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| `/` | Focus search |
| `Ctrl/Cmd + K` | Focus tutor input |
| `Esc` | Close toolbar/dropdown |
| `← / →` | Previous / Next page |
| `E` | Explain selection |
| `A` | Ask about selection |
| `L` | Elaborate selection |
| `H` | Highlight selection |
| `N` | Add note |
| `C` | Copy selection |

---

## 🏗 Project Structure

```
DocuMind/
├── backend/                    # FastAPI + Python
│   ├── app/
│   │   ├── routes/             # API endpoints
│   │   ├── services/           # Core logic
│   │   │   ├── pdf_processor.py    # PyMuPDF extraction
│   │   │   ├── chunker.py          # Smart chunking with overlap
│   │   │   ├── embeddings.py       # sentence-transformers
│   │   │   ├── vector_store.py     # ChromaDB wrapper
│   │   │   ├── selection_matcher.py # 3-tier fuzzy matching
│   │   │   ├── retriever.py        # Context building + token budget
│   │   │   ├── tutor.py            # LLM orchestration
│   │   │   ├── prompts.py          # System prompts + templates
│   │   │   └── llm/                # OpenAI-compatible LLM provider
│   │   ├── routes/               # API endpoints
│   │   ├── models.py             # SQLAlchemy models
│   │   └── schemas.py            # Pydantic schemas
│   ├── tests/                    # 152 tests
│   └── requirements.txt
│
├── frontend/                     # React 18 + Vite
│   ├── src/
│   │   ├── components/           # React components
│   │   │   ├── Library.jsx       # Document library
│   │   │   ├── Workspace.jsx     # Split-screen workspace
│   │   │   ├── PDFViewer.jsx     # PDF.js wrapper
│   │   │   ├── TutorPanel.jsx    # AI chat panel
│   │   │   ├── SelectionToolbar.jsx # Floating toolbar
│   │   │   └── Settings.jsx      # Settings panel
│   │   ├── hooks/                # Zustand stores
│   │   ├── services/             # API + SSE client
│   │   └── styles/               # Aurora Glass design system
│   └── package.json
│
├── storage/                      # Uploaded PDFs, SQLite, ChromaDB (gitignored)
├── launch.command                # macOS launcher
├── launch.bat                    # Windows batch launcher
├── launch.ps1                    # PowerShell launcher
├── launch.py                     # Cross-platform Python launcher
├── launch.command                # macOS double-click launcher
├── launch.ps1                    # PowerShell launcher
└── README.md
```

---

## 🧪 Testing

```bash
# Backend tests
cd backend
pytest tests/ -v

# Frontend tests
cd frontend
npx vitest run

# All tests
cd backend && pytest tests/ -v
cd ../frontend && npx vitest run
```

**Test Coverage:**
- Backend: 152 tests (upload, chunking, embeddings, retrieval, chat, highlights, search)
- Frontend: 5 component tests (SelectionToolbar)

---

## 🔧 Troubleshooting

| Issue | Solution |
|-------|----------|
| **"LLM not configured"** | Check `backend/.env` has valid `LLM_BASE_URL` and `LLM_API_KEY` |
| **PDF won't load** | Ensure file is valid PDF (not scanned/image-only) |
| **No streaming response** | Check Ollama is running (`ollama serve`) |
| **Port 8000/5173 in use** | `lsof -i :8000` / `lsof -i :5173` then kill process |
| **"No such table" errors** | Delete `storage/` folder and restart backend |
| **Upload stuck at 0%** | Check backend logs; ensure file is valid PDF |
| **Highlights not appearing** | Only works on pages with extractable text layer |

---

## 📦 Deployment

### Development
```bash
# Backend
cd backend && uvicorn app.main:app --reload

# Frontend
cd frontend && npm run dev
```

### Production Build
```bash
# Frontend
cd frontend && npm run build
# Serves from dist/ via nginx or similar
```

### Docker (Coming Soon)
```dockerfile
# docker-compose.yml with backend, frontend, ollama
```

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

---

## 🙏 Acknowledgments

- **FastAPI** — Modern, fast web framework
- **PDF.js** — Mozilla's PDF renderer
- **ChromaDB** — Vector database
- **sentence-transformers** — Embeddings
- **Ollama** — Local LLM runtime
- **Aurora Glass** — Design inspiration

---

<p align="center">
  Made with ❤️ for students, researchers, and lifelong learners
</p>
