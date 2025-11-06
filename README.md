# 📚 Promptless - AI-Powered Documentation Intelligence

An intelligent system that automatically analyzes code changes and suggests documentation updates using vector similarity search and AI.

## ✨ Features

- 🔍 **Semantic Search**: Vector similarity search through documentation using Redis Stack
- 🤖 **AI-Powered Analysis**: Intelligent change analysis and suggestion generation using OpenAI
- 📝 **Smart Updates**: Automatic documentation update suggestions with diff view
- 🎯 **Relevance Scoring**: Intelligent similarity scoring for document chunks
- 🎨 **Beautiful UI**: Modern, responsive React TypeScript interface inspired by GitHub PR reviews
- ⚡ **Fast & Efficient**: Optimized chunking and parallel processing

## 🏗️ Project Structure

```
Promptless/
├── backend/                 # FastAPI backend
│   ├── app/
│   │   ├── main.py          # FastAPI app entry point
│   │   ├── models/          # Pydantic models
│   │   │   └── doc_models.py
│   │   ├── services/        # Business logic
│   │   │   ├── doc_intelligence_service.py
│   │   │   ├── doc_ingestion_service.py
│   │   │   └── redis_service.py
│   │   └── routers/         # API routes
│   │       └── doc_router.py
│   ├── requirements.txt
│   └── env.example
├── frontend/                # React TypeScript frontend
│   ├── src/
│   │   ├── pages/           # Page components
│   │   │   ├── ChangeSummaryPage.tsx
│   │   │   └── ReviewChangesPage.tsx
│   │   ├── types.ts         # TypeScript types
│   │   ├── App.tsx          # Main app with routing
│   │   └── main.tsx
│   └── package.json
└── CapDoc/                  # Sample documentation
```

## 🚀 Getting Started

### Prerequisites

- Python 3.9+
- Node.js 16+
- Redis Stack (for vector search)
- OpenAI API Key

### 1. Redis Setup

Install and start Redis Stack:

```bash
# macOS
brew tap redis-stack/redis-stack
brew install redis-stack

# Start Redis
redis-stack-server

# Or using Docker
docker run -d --name redis-stack -p 6379:6379 redis/redis-stack:latest
```

### 2. Backend Setup

```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp env.example .env
# Edit .env and add your OpenAI API key:
# OPENAI_API_KEY=your_api_key_here
# REDIS_HOST=localhost
# REDIS_PORT=6379

# Run the server
uvicorn app.main:app --reload --port 8000
```

The backend will be available at `http://localhost:8000`
API documentation: `http://localhost:8000/docs`

### 3. Ingest Documentation

Before using the frontend, you need to ingest your documentation:

```bash
# Use the ingest endpoint
curl -X POST "http://localhost:8000/docs/ingest/directory" \
  -H "Content-Type: application/json" \
  -d '{
    "directory_path": "/path/to/your/docs",
    "source_type": "local"
  }'
```

### 4. Frontend Setup

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

The frontend will be available at `http://localhost:5173`

## 💡 How to Use

### Step 1: Enter Change Summary

1. Open the app at `http://localhost:5173`
2. Enter a description of your changes (e.g., "Updated OTP validation API to require email verification")
3. Click "🔍 Search Similar Documents"

### Step 2: Review Search Results

- View documents ranked by similarity score
- High-relevance chunks (>70% similarity) are auto-selected
- Click on cards to toggle selection
- Review chunk previews to verify relevance

### Step 3: Generate Suggestions

- Click "✨ Generate Update Suggestions"
- The AI will analyze selected chunks and generate update suggestions
- You'll be redirected to the Review page

### Step 4: Review Changes

- View file-by-file changes with diff view
- Expand/collapse files to see detailed changes
- See side-by-side comparison of original vs suggested text
- Actions available: Approve, Edit, or Reject per file

## 🔌 API Endpoints

### Document Search
```
POST /docs/search
Body: { "query": "your change summary" }
```

### Generate Update Suggestions
```
POST /docs/suggest-updates
Body: {
  "chunk_ids": ["doc_chunk:{doc_id}:{chunk_index}", ...],
  "change_summary": "description of changes"
}
```

### Ingest Documentation
```
POST /docs/ingest/directory
Body: {
  "directory_path": "/path/to/docs",
  "source_type": "local"
}
```

### Document Stats
```
GET /docs/stats
```

## 🛠️ Development

### Backend Commands

```bash
# Run with auto-reload
uvicorn app.main:app --reload

# Run with custom host/port
uvicorn app.main:app --host 0.0.0.0 --port 8000

# View logs
tail -f logs/app.log
```

### Frontend Commands

```bash
# Development
npm run dev

# Build for production
npm run build

# Preview production build
npm run preview

# Lint
npm run lint
```

## 🔧 Configuration

### Backend Environment Variables (.env)

```env
OPENAI_API_KEY=your_openai_api_key
REDIS_HOST=localhost
REDIS_PORT=6379
```

### Frontend API Configuration

Edit `API_BASE_URL` in `src/pages/ChangeSummaryPage.tsx` if backend is on a different port.

## 📊 How It Works

1. **Document Ingestion**: Documents are chunked (150 words per chunk) and embedded using OpenAI's text-embedding-3-small model
2. **Vector Storage**: Embeddings are stored in Redis Stack with metadata
3. **Semantic Search**: User's change summary is embedded and similar chunks are retrieved using KNN search
4. **AI Analysis**: Selected chunks are analyzed by GPT-4o-mini to generate specific update suggestions
5. **Change Generation**: AI generates updated text for each chunk, preserving formatting and structure

## 🎨 UI Features

- **Gradient Background**: Beautiful purple gradient on search page
- **Similarity Badges**: Color-coded badges (green >80%, yellow >60%, gray <60%)
- **Auto-selection**: Smart auto-selection of high-relevance chunks
- **Diff View**: Side-by-side comparison of original vs suggested changes
- **Responsive Design**: Works beautifully on mobile and desktop
- **Loading States**: Smooth loading indicators for async operations

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## 📝 License

This project is licensed under the MIT License.

## 🙏 Acknowledgments

- OpenAI for embeddings and text generation
- Redis Stack for vector search capabilities
- React and Vite for the amazing frontend tools
