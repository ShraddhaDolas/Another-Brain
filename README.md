# Another Brain — document RAG chatbot

Upload documents and books, ask questions grounded in their contents, and inspect the excerpts used to answer. The app uses a React/Vite frontend, a FastAPI backend, LangChain for parsing/chunking/embeddings/retrieval, LangGraph for the retrieval-and-answer flow, Google Gemini models, and a persistent local Chroma vector index.

## Requirements

- Python 3.11+
- Node.js 20+
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey). Gemini model access and free-tier quotas vary by account and region; Google may change which models are available on the free tier.

## Run locally

1. Create the backend environment and configuration:

   ```powershell
   cd backend
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

   On macOS/Linux, activate with `source .venv/bin/activate` and copy the example with `cp .env.example .env`.

2. Put your key in `backend/.env`:

   ```dotenv
   GEMINI_API_KEY=your_key_here
   ```

   The key is read only by the backend. Optional settings are `GEMINI_CHAT_MODEL` (default `gemini-2.5-flash`), `GEMINI_EMBEDDING_MODEL` (default `gemini-embedding-001`), `MAX_UPLOAD_MB` (default `50`, maximum `500`), and `FRONTEND_ORIGIN` (default `http://localhost:5173`).

3. Start the API from the `backend` directory:

   ```powershell
   uvicorn app.main:app --reload --port 8000
   ```

4. In another terminal, install and start the frontend:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

   Open the local URL printed by Vite (usually `http://localhost:5173`). The development server proxies `/api` requests to the backend.

## Supported documents and limits

- PDF: text-based PDFs. Scanned/image-only PDFs need OCR before upload; password-protected files are not supported.
- DOCX: paragraphs and tables. Word pagination is not available from the document text parser.
- EPUB: readable HTML chapters/sections.
- TXT and Markdown: UTF-8 text.

Legacy `.doc`, `.docm`, `.pptx`, `.xlsx`, `.rtf`, and image files are not parsed. Uploads are limited to 50 MB by default (configurable). Text is split into overlapping chunks for retrieval; answers cite the source filename and PDF page when page information exists.

## Storage and privacy

This is a local, single-user development app with no authentication or hosted database. Uploaded originals, the SQLite document catalog, and the persistent Chroma index are kept under `backend/uploads/` and `backend/data/`. Deleting a document in the library removes its local file and indexed chunks. Document text is sent to Gemini for embedding during indexing, and retrieved excerpts plus your question/conversation history are sent to Gemini to generate an answer. Do not use this setup for sensitive documents unless that data flow is appropriate for you.

## Checks

Run backend parser tests from `backend` with `pytest`. Run the frontend production check from `frontend` with `npm run build`.