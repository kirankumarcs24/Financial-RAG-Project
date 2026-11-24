# ReguLens — Frontend UI

Indian Financial Regulatory Intelligence Platform (Academic Research Prototype).

## Technology Stack
- **Framework:** React 18 + Vite 5 + TypeScript
- **Styling:** Tailwind CSS v3 (Institutional color palette: Deep Navy, Warm Ivory, Muted Antique Gold)
- **Icons:** Lucide React
- **Routing:** React Router v6

## Getting Started

### 1. Install Dependencies
```bash
npm install
```

### 2. Configure Environment (Optional)
By default, the frontend connects to `http://localhost:8000`. To customize the backend URL:
```bash
cp .env.example .env.local
# Edit VITE_API_BASE_URL=http://localhost:8000
```

### 3. Start Development Server
```bash
npm run dev
```
The application will be accessible at: `http://localhost:5173`

### 4. Production Build & Preview
```bash
npm run build
npm run preview
```
The production bundle is compiled into `frontend/dist/`.

## Pages & Architecture
- **Home (`/`):** Hero with regulator filtering & historical document toggle, real corpus metrics (4 documents, 501 pages, 2,684 chunks), and regulator overviews.
- **Ask ReguLens (`/ask`):** Core search and question-answering tool. Displays grounded answers with interactive citation tags linking directly to evidence chunks, citation validation status, and withdrawn document warnings.
- **Document Library (`/library`):** Indexed regulatory documents across RBI, SEBI, and IRDAI with real page counts, chunk counts, publication dates, and lifecycle statuses.
- **How It Works (`/how-it-works`):** Interactive 9-stage pipeline breakdown (Ingestion → Hierarchy → Chunking → BM25 + BGE-M3 → RRF → Reranker → Gemini → Citation Validation → Grounded Answer).
- **About (`/about`):** Research objectives, limitations, academic disclaimer, and technology stack.
