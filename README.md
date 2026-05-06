# ⚖️ Court Companion

**An AI-powered legal assistant for self-represented litigants in India.**

> Built for the **AIC × Anthropic Hackathon** — Track 4: Governance & Collaboration

---

## 💡 The Problem

India has **5 crore+ pending court cases** and only **1 lawyer for every 1,700 citizens**. For millions of ordinary people — a shopkeeper whose cheque bounced, a tenant facing illegal eviction, a woman filing for maintenance — hiring a lawyer is either unaffordable or inaccessible.

These self-represented litigants face a system designed for professionals:

- 📜 **Court orders written in dense legalese** they can't understand
- ⏰ **Statutory deadlines they don't know exist** — miss a 15-day window and you lose your right to file
- 📝 **Procedural paperwork** that must follow exact statutory formats or gets rejected
- 😰 **Courtroom anxiety** from not knowing what to expect at a hearing

Most of these people don't need a lawyer for their entire case — they need someone to **explain the process, track the deadlines, and help with the paperwork**. That's exactly what Court Companion does.

## 🎯 What Court Companion Does

Court Companion is an AI assistant that guides self-represented litigants through **procedural** aspects of their court case — the "how" of the legal system, not the "what to argue." It speaks in plain language, cites real statutes, and knows when to step back and connect you with free legal aid.

**What it does:**
- Explains court documents in simple language with statutory citations
- Tracks your deadlines so you never miss a limitation period
- Drafts standard legal paperwork (notices, complaints, applications, appeals)
- Prepares you for what to expect at tomorrow's hearing

**What it deliberately does NOT do:**
- Predict case outcomes or tell you who will win
- Give strategic legal advice (settlement amounts, what to argue)
- Handle criminal defense — those cases go straight to legal aid

Every legal claim the system makes is **grounded in retrieved text from actual Indian statutes** — never hallucinated.

---

## ✨ Features

| Feature | Description |
|---|---|
| 📄 **Document Decoder** | Upload a court order, summons, or notice — get a plain-language explanation with statutory citations |
| 🗺️ **Procedural Navigator** | Understand where your case stands and what comes next |
| ✍️ **Draft Generator** | Auto-generate first drafts of legal notices, complaints, applications, and appeals |
| ✅ **Cross-Model Verification** | Every generated draft is reviewed by a second LLM against a statutory checklist before you see it |
| ⏰ **Deadline Tracker** | Automatic limitation-period calculation (Section 138 notices, RTI appeals, consumer complaints, etc.) |
| 📋 **Hearing Prep** | Get a one-page brief the day before your hearing: what to expect, what to bring, what to say |
| 🤝 **Legal Aid Handoff** | When a matter requires a real lawyer, the system says so — and pre-fills your NALSA Form A for free legal aid |

---

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- An [Anthropic API key](https://console.anthropic.com/)
- ~2 GB disk space (for embedding model + vector DB)

### 1. Clone & install

```bash
git clone https://github.com/AtharvaDalvi2703/Court-companion.git
cd Court-companion
pip install -r requirements.txt
```

### 2. Configure environment

Copy the example env file and fill in your API key:

```bash
cp .env.example .env
```

Edit `.env`:

```env
ANTHROPIC_API_KEY=sk-ant-...

# Models (defaults work out of the box)
MAIN_MODEL=claude-sonnet-4-5-20250929
ANALYSER_MODEL=claude-sonnet-4-5-20250929
GENERATOR_MODEL=claude-sonnet-4-5-20250929
VERIFIER_MODEL=claude-sonnet-4-5-20250929
HEARING_PREP_MODEL=claude-haiku-4-5-20251001

# Embedding model (runs locally via sentence-transformers)
EMBEDDING_MODEL=BAAI/bge-m3
```

### 3. Ingest the legal corpus (one-time)

This parses all bare acts and Supreme Court judgments into the vector database:

```bash
python -m src.ingest.ingest_corpus
```

You should see progress output and a final summary showing 100+ chunks ingested.

### 4. Launch the app

```bash
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

---

## 🏗️ Architecture

Court Companion uses a **five-node LangGraph pipeline** where the Main Node acts as the sole orchestrator and the only node permitted to write to the database.

```
USER INPUT (text + optional PDF)
       │
       ▼
  ┌─────────┐
  │  Parser  │  ← PyMuPDF (only if PDF uploaded)
  └────┬─────┘
       ▼
  ┌─────────────────────────────────────────────────┐
  │                   MAIN NODE                      │
  │  • Loads case state from SQLite                  │
  │  • Retrieves top-K from ChromaDB (RAG)          │
  │  • Calls Analyser → gets structured actions      │
  │  • Calls Doc Generator → Verifier (if draft)    │
  │  • Calls Hearing Prep (if hearing ≤ 48h)        │
  │  • Writes all updates to SQLite                  │
  │  • Composes user-facing reply with citations     │
  └─────────────────────────────────────────────────┘
       │
       ▼
  USER REPLY (chat + citations + draft preview)
```

### The Five Nodes

| # | Node | Model | Responsibility |
|---|------|-------|----------------|
| 1 | **Main Node** | Claude Sonnet | Orchestrator, state manager, user-facing reply composer. Only node that writes to SQLite. |
| 2 | **Analyser** | Claude Sonnet | Reads case state + user message + RAG results → produces structured `AnalyserOutput` (observations, actions, citations). Read-only. |
| 3 | **Doc Generator** | Claude Sonnet | Fills Jinja2 templates with case facts and RAG-grounded statutory language. |
| 4 | **Verifier** | Claude Sonnet | Cross-checks generated drafts against YAML statutory checklists. Different model family recommended in production. |
| 5 | **Hearing Prep** | Claude Haiku | Generates a concise hearing-day brief from case state. |

---

## 📁 Project Structure

```
project/
├── app.py                          # Streamlit entry point
├── config.py                       # Environment loader & path constants
├── requirements.txt
├── .env                            # API keys (not committed)
├── .env.example
│
├── data/
│   ├── bare_acts/                  # 14 Indian statutes (PDF)
│   ├── sc_judgments/               # Supreme Court judgments (PDF)
│   ├── templates/                  # 6 Jinja2 legal document templates
│   └── checklists/                 # 6 YAML statutory checklists
│
├── corpus/
│   └── chroma_db/                  # ChromaDB vector store (auto-created)
│
├── db/
│   └── courtcompanion.db          # SQLite database (auto-created)
│
├── logs/
│   └── run.log                     # Structured node-level execution logs
│
├── src/
│   ├── models/                     # Pydantic & SQLModel schemas
│   │   ├── case.py                 # Case, Event, Attachment, Deadline
│   │   ├── analyser_output.py      # AnalyserOutput, Citation, RecommendedAction
│   │   ├── generator_output.py     # GeneratorOutput
│   │   └── verifier_output.py      # VerifierOutput
│   │
│   ├── nodes/                      # LLM node implementations
│   │   ├── main_node.py            # Orchestrator (largest file)
│   │   ├── analyser.py
│   │   ├── doc_generator.py
│   │   ├── verifier.py
│   │   └── hearing_prep.py
│   │
│   ├── tools/                      # Non-LLM utilities
│   │   ├── rag.py                  # ChromaDB retrieval + BGE-M3 embeddings
│   │   ├── state_io.py             # SQLite CRUD via SQLModel
│   │   ├── parser.py               # PDF text extraction (PyMuPDF)
│   │   ├── limitation.py           # Statutory deadline calculator
│   │   ├── template_filler.py      # Jinja2 template renderer
│   │   └── logger.py               # Structured logging + retry wrapper
│   │
│   ├── graph/
│   │   └── build_graph.py          # LangGraph StateGraph definition
│   │
│   ├── prompts/                    # System prompts for each LLM node
│   │   ├── main_node_prompt.py
│   │   ├── analyser_prompt.py
│   │   ├── doc_generator_prompt.py
│   │   ├── verifier_prompt.py
│   │   └── hearing_prep_prompt.py
│   │
│   └── ingest/
│       └── ingest_corpus.py        # One-time corpus → ChromaDB ingestion
│
└── tests/
    └── eval_set.json               # 20 procedural Q&A pairs for evaluation
```

---

## 📜 Supported Case Types

| Case Type | Key Features |
|-----------|-------------|
| **Section 138 — Cheque Bounce** | Notice drafting, complaint drafting, 15-day / 30-day deadline tracking |
| **Consumer Disputes** | 2-year limitation tracking, complaint structure |
| **Money Recovery** | 3-year limitation, civil suit guidance |
| **RTI (Right to Information)** | First appeal drafting, 30-day / 90-day deadline tracking |
| **Tenancy Disputes** | Procedural navigation, eviction defense |
| **Maintenance (Domestic)** | Procedural guidance |
| **MACT (Motor Accident Claims)** | Procedural guidance |
| **Family (Section 13B — Mutual Divorce)** | Procedural guidance |

For any case type, if the matter requires substantive legal judgment beyond procedure, the system triggers a **handoff to free legal aid** (DLSA).

---

## 📝 Document Templates

Six Jinja2 templates with matching statutory verification checklists:

| Template | Use Case | Key Statute |
|----------|----------|-------------|
| `s138_notice` | Demand notice for cheque bounce | NI Act 1881, §138 |
| `s138_complaint` | Criminal complaint for cheque bounce | NI Act 1881, §142 |
| `adjournment_application` | Request to postpone a hearing | CPC 1908 |
| `set_aside_order9_rule13` | Set aside ex-parte order | CPC 1908, Order IX Rule 13 |
| `nalsa_form_a` | Application for free legal aid | LSA Act 1987, §12 |
| `rti_first_appeal` | First appeal against PIO non-response | RTI Act 2005, §19(1) |

---

## 🛡️ Safety Guardrails

Court Companion is designed to be **conservative and safe**:

- **No outcome predictions** — the system never predicts who wins or what a judge will decide
- **No strategic legal advice** — no guidance on settlements, plea bargaining, or cross-examination
- **No criminal defense** — pure criminal cases are immediately routed to legal aid
- **Citation-grounded** — every legal claim is backed by a retrieved chunk from the statutory corpus
- **Automatic handoff** — when a matter exceeds procedural guidance, the system recommends free legal aid and pre-fills the application
- **Input sanitization** — LLM outputs are validated and sanitized before database writes to prevent invalid state
- **Retry with backoff** — all API calls include automatic retry logic for resilience

---

## 🗄️ Database Schema

SQLite via SQLModel with four tables:

- **`cases`** — Core case state (title, type, role, procedural stage, key facts, hearing dates, handoff status)
- **`events`** — Chronological timeline (filings, hearings, orders, notices)
- **`attachments`** — Uploaded and generated documents
- **`deadlines`** — Statutory and procedural deadlines

The calendar view is computed from `cases.next_hearing_date` + `deadlines.due_date`.

---

## 📊 Legal Corpus

The RAG pipeline is built on **14 Indian bare acts** and **2 Supreme Court judgments**, chunked and embedded using [BGE-M3](https://huggingface.co/BAAI/bge-m3) into a local ChromaDB instance:

- Negotiable Instruments Act, 1881
- Code of Civil Procedure, 1908
- Limitation Act, 1963
- Bharatiya Nyaya Sanhita, 2023 (BNS)
- Bharatiya Sakshya Adhiniyam, 2023 (BSA)
- Consumer Protection Act, 2019
- Legal Services Authorities Act, 1987
- Right to Information Act, 2005
- Hindu Marriage Act, 1955
- Indian Evidence Act, 1872
- Indian Contract Act, 1872
- Maharashtra Court-Fees Act
- Motor Vehicles Act, 1988
- Transfer of Property Act, 1882

---

## 🔧 Tech Stack

| Component | Technology |
|-----------|-----------|
| **Orchestration** | LangGraph |
| **LLM Provider** | Anthropic (Claude) |
| **Vector Database** | ChromaDB (local) |
| **Embeddings** | BAAI/bge-m3 via sentence-transformers (local) |
| **PDF Parsing** | PyMuPDF |
| **Templates** | Jinja2 |
| **State Storage** | SQLite via SQLModel |
| **Validation** | Pydantic v2 |
| **Frontend** | Streamlit |
| **Logging** | Python logging → `logs/run.log` |

---

## 🧪 Evaluation

The `tests/eval_set.json` file contains 20 procedural Q&A pairs covering:

- Section 138 procedure and limitation periods
- Set-aside applications under Order 9 Rule 13
- RTI first appeal timing
- Consumer complaint limitation
- Free legal aid eligibility
- Written statement deadlines

These are designed for manual evaluation of retrieval quality and response accuracy.

---

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📄 License

This project is built for the AIC × Anthropic Hackathon. See the repository for license details.

---

## ⚠️ Disclaimer

Court Companion is a **procedural guidance tool**, not a substitute for legal counsel. It provides information about court procedures and helps with standard paperwork — it does not provide legal advice. For matters requiring legal judgment, the system will recommend consulting a lawyer or applying for free legal aid through your nearest District Legal Services Authority (DLSA).