# Court Companion — Build Instructions for Antigravity Agent

You are building a working prototype called **Court Companion** for the AIC × Anthropic Hackathon (Track 4: Governance & Collaboration). This document tells you exactly what to build, how to build it, in what order, and what every file must contain. Read this entire document before writing any code.

This is a real product for self-represented litigants in India. The user has already done the planning and downloaded the legal corpus. Your job is to implement the system as specified, with no architectural deviation.

---

## Section A — Mandatory Reading Before Coding

### A.1 What this product does

Court Companion helps a person who is fighting their own court case in India (without a lawyer) to:

1. Decode court documents (orders, summons, notices, opposite party filings) into plain language
2. Understand where their case is procedurally and what comes next
3. Generate first drafts of standard procedural applications (legal notices, adjournment applications, set-aside applications, legal aid forms)
4. Track deadlines and compute limitation periods
5. Get a hearing prep brief the day before each hearing
6. Be routed to free legal aid (DLSA) when the matter goes beyond what a self-represented litigant can safely handle

The user is typically not English-fluent, may have low legal literacy, and is anxious about a court date. The system must be conservative, cite its sources, and never make strategic legal judgments.

### A.2 Hard constraints — DO NOT violate

1. **No fine-tuning of any model.** Use base models with prompting + RAG only.
2. **No outcome predictions.** The system does not predict who wins, who loses, or what the judge will decide.
3. **No strategic legal advice.** No advice on settlement amounts, whether to appeal, plea bargaining, cross-examination strategy, or final written arguments.
4. **No criminal defense.** Pure criminal cases must route to handoff. Section 138 (cheque bounce) is acceptable because it is quasi-criminal/compoundable.
5. **Every legal claim the system makes must be backed by a retrieved citation** from the legal corpus. No ungrounded statements about Indian law.
6. **All state mutations go through one node (Main Node).** No other node may write to SQLite.
7. **Document generation must pass through the Verifier** before being shown to the user.
8. **Use the exact model identifiers** specified in `.env`. Do not substitute models.
9. **Do not invent legal procedure.** If the corpus does not contain an answer, the system says so and recommends consulting legal aid.
10. **Use the exact folder and file names** specified in this document.

### A.3 What is already done (do not redo)

- Folder structure exists at the project root (the user is working in `D:\hackathon\claude\project\`)
- Legal corpus is downloaded:
 - `data/bare_acts/` contains all bare acts (NI Act 1881, CPC 1908, Limitation Act 1963, BNSS 2023, Consumer Protection Act 2019, Legal Services Authorities Act 1987, BSA 2023, HMA 1955, RTI Act 2005, Indian Evidence Act 1872, Indian Contract Act 1872, Maharashtra Court-Fees Act, Motor Vehicles Act 1988, Transfer of Property Act 1882). File names vary; treat all PDFs in this folder as ingestable.
 - `data/sc_judgments/` contains two SC judgments (Sanjabij Tari, Makwana Mangaldas)
 - `data/forms/` is empty (you will leave it empty; templates are generated separately)
 - `data/templates/` is empty (you will create Jinja templates here)
 - `data/checklists/` is empty (you will create YAML checklists here)
- `.env` is already created with API keys. Do not overwrite it.
- `.env.example`, `.gitignore`, `requirements.txt` exist. Do not overwrite unless they are missing or empty.
- Python dependencies are already installed via `pip install -r requirements.txt`.

### A.4 What you are building

A Streamlit application with a LangGraph backend. Five LLM nodes orchestrated by LangGraph, all calling Groq's API. ChromaDB for vector retrieval over the legal corpus. SQLite for case state. PyMuPDF for PDF parsing. Jinja2 for document templates. The user interacts through a chat interface.

---

## Section B — Architecture Specification

### B.1 The five LLM nodes

Each node has one specific job. Do not let any node do another node's job.

**Node 1: Main Node** (Planner + State Updater + User-Facing Composer)
- Model: `llama-3.3-70b-versatile`
- Sole node that talks to the user. No other node generates user-facing text.
- Responsibilities (in order):
 1. Receive user message and (optional) parsed PDF text
 2. Classify the user's intent and which case it relates to (Active / Pre-Case / new)
 3. Load relevant case state from SQLite
 4. Call the Analyser with: user message, parsed document text, case state, top-K RAG retrievals
 5. Receive Analyser's structured recommendations
 6. Decide which recommendations need user confirmation (any action that creates a deadline, generates a draft, or triggers handoff) versus which auto-update (observations, posture inferences)
 7. If a draft is needed: call Document Generator → Verifier → store result
 8. If hearing prep is needed: call Hearing Prep node
 9. Write all confirmed updates to SQLite via the state_io tool
 10. Compose the final user-facing reply with inline citation chips

**Node 2: Analyser**
- Model: `llama-3.3-70b-versatile`
- READ-ONLY. Cannot write to SQLite. Cannot generate user-facing text.
- Responsibilities:
 1. Read case state, user message, parsed document, RAG retrievals
 2. Produce a structured Pydantic output with: observations (list), recommended_actions (list of typed actions), handoff_recommended (bool), handoff_reason (str | null), citations (list of source references), confidence (low/medium/high)
 3. The Analyser absorbs what would otherwise be separate nodes: Document Decoder, What-Just-Happened, Opposite Party Analyser, Handoff Detector, and Situation Navigator. There is only one Analyser; its prompt instructs it to handle whichever sub-task is appropriate based on the inputs.

**Node 3: Document Generator**
- Model: `llama-3.3-70b-versatile`
- Triggered only by Main Node when a draft is required.
- Responsibilities:
 1. Load the relevant Jinja template from `data/templates/`
 2. Query RAG for the statutory requirements of that document type
 3. Extract relevant facts from case state and user input
 4. Fill the Jinja template
 5. Return: rendered draft (str), template_used (str), key_facts_used (dict)

**Node 4: Verifier**
- Model: `openai/gpt-oss-120b` (intentionally a different model family from the Generator)
- Triggered only after Document Generator produces a draft.
- Responsibilities:
 1. Load the corresponding YAML checklist from `data/checklists/`
 2. Read the generated draft
 3. Confirm each statutory requirement on the checklist is present
 4. Return structured output: passed (bool), missing_items (list), suggestions (list)
- If verification fails, Main Node either retries Generator with feedback (max 1 retry) or surfaces the missing items to the user with the partial draft.

**Node 5: Hearing Prep**
- Model: `llama-3.1-8b-instant` (small/fast — this is template-heavy generation)
- Triggered when next hearing is within 48 hours OR when user explicitly asks for prep.
- Responsibilities:
 1. Read case state (procedural stage, next hearing purpose, key facts, recent events)
 2. Generate a one-page brief: stage of case, what is likely to happen, what to bring, what to say if asked basics, courtroom procedural reminders
 3. Return: brief (markdown str)

### B.2 Non-LLM utility (no node, called as needed)

**Limitation Calculator**
- Pure Python function in `src/tools/limitation.py`
- Given: cause_of_action_date, action_type (e.g., "appeal", "set_aside", "138_complaint")
- Returns: limitation_period_days, deadline_date, days_remaining, statutory_source (e.g., "Limitation Act, 1963 — Schedule, Article 116")
- Uses a hardcoded mapping table for the most common limitation periods (defined inside the file).

### B.3 Data flow per user turn

```
USER INPUT (text + optional PDF)
↓
[Parser tool] (only if PDF) — extracts text via PyMuPDF
↓
[MAIN NODE]
 ├─ load case state from SQLite (via state_io tool)
 ├─ retrieve top-K from ChromaDB based on user query + parsed text
 ├─ call ANALYSER with (state, message, parsed_text, retrievals)
↓
[ANALYSER]
 └─ returns structured AnalyserOutput
↓
[MAIN NODE]
 ├─ classify each recommended action: auto-apply OR needs user confirmation
 ├─ if draft requested:
 │ ├─ call DOC GENERATOR → returns draft
 │ └─ call VERIFIER → returns pass/fail + missing items
 ├─ if hearing within 48h or user asked: call HEARING PREP → returns brief
 ├─ write confirmed updates to SQLite
 ├─ compose user-facing reply with citation chips
↓
USER REPLY (chat message + citation expansions + draft preview if any)
```

### B.4 State schema (SQLite via SQLModel)

Two tables: `active_cases` and `pre_cases`. Identical schema. Plus an `events` table for chronological events linked by case_id, and an `attachments` table for uploaded/generated documents.

**Case fields (use these exact field names):**
- `case_id` (primary key, UUID string)
- `case_title` (str)
- `cnr_number` (str | null)
- `court_name` (str | null)
- `case_type` (str — enum: s138, consumer, money_recovery, tenancy, maintenance, rti, mact, family_13b, other)
- `user_role` (str — enum: complainant, accused, petitioner, respondent, plaintiff, defendant, applicant)
- `opposite_party_name` (str | null)
- `procedural_stage` (str — enum: pre_filing, pleadings, evidence, arguments, judgment_reserved, disposed)
- `last_updated` (datetime)
- `next_hearing_date` (date | null)
- `next_hearing_purpose` (str | null)
- `key_facts` (JSON — case-type-specific dict)
- `next_hearing_brief` (text | null)
- `handoff_recommended` (bool, default false)
- `handoff_reason` (text | null)
- `dlsa_contact` (text | null)
- `user_notes` (text | null)
- `system_observations` (text | null)
- `status` (str — enum: active, pre_case, archived)

**Events table:**
- `event_id` (UUID)
- `case_id` (FK to cases)
- `event_date` (date)
- `event_type` (str — enum: filing, hearing, order_received, notice_received, document_filed, deadline_set, handoff_triggered)
- `description` (text)
- `source` (str — enum: user_reported, document_derived, system_inferred)
- `confirmed_by_user` (bool, default false)

**Attachments table:**
- `attachment_id` (UUID)
- `case_id` (FK)
- `kind` (str — enum: uploaded, generated, opposite_party)
- `doc_type` (str — e.g., "s138_notice", "order_sheet", "written_statement")
- `file_path` (str)
- `parsed_text` (text)
- `system_explanation` (text | null)
- `created_at` (datetime)

**Deadlines table:**
- `deadline_id` (UUID)
- `case_id` (FK)
- `description` (text)
- `due_date` (date)
- `source` (str — e.g., "Limitation Act 1963, Article 116")
- `confirmed_by_user` (bool)

Calendar is a SQL view over `next_hearing_date` from cases plus all rows from `deadlines`. Do not create a separate calendar table.

### B.5 Confirmation policy

- **Auto-apply (no confirmation):** observations, procedural posture inferences, system_observations updates, handoff_recommended flag setting
- **Needs confirmation:** new dates added to calendar, new events added to timeline (when source is system_inferred), generated drafts being marked as final, handoff being acted on (calling DLSA contact)

When confirmation is needed, the Main Node returns a reply that includes both the auto-applied updates AND a small inline confirmation chip for the action-needing items. The UI renders these as click-to-confirm.

---

## Section C — Tech Stack (final, no substitutions)

| Component | Library / Service |
|---|---|
| Orchestration | LangGraph |
| LLM provider | Groq (free tier) |
| LLM client | `groq` Python SDK |
| Vector DB | ChromaDB (local persistence) |
| Embeddings | Google `text-embedding-004` via `google-generativeai` |
| PDF parsing | PyMuPDF (`fitz`) |
| Templates | Jinja2 |
| State storage | SQLite via SQLModel |
| Validation | Pydantic v2 |
| Frontend | Streamlit |
| YAML | PyYAML |
| Dataframes | pandas (for some UI) |
| Env | python-dotenv |

Final submission swap: when Anthropic API credits arrive, the only change is in `src/nodes/*.py` — replace `groq.Groq` client with `anthropic.Anthropic` and update model names. Architecture is identical.

---

## Section D — Project Structure (build exactly this)

```
project/
├── .env                            # already exists, do not touch
├── .env.example                    # already exists
├── .gitignore                      # already exists
├── README.md                       # leave for later
├── requirements.txt                # already exists
├── app.py                          # Streamlit entry point — YOU CREATE
├── config.py                       # env loader — YOU CREATE
├── data/
│   ├── bare_acts/                  # already populated
│   ├── sc_judgments/               # already populated
│   ├── forms/                      # empty, leave empty
│   ├── templates/                  # YOU POPULATE with .j2 files
│   └── checklists/                 # YOU POPULATE with .yaml files
├── corpus/
│   └── chroma_db/                  # YOU CREATE via ingest script
├── db/
│   └── courtcompanion.db           # auto-created on first run
├── src/
│   ├── __init__.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── case.py
│   │   ├── analyser_output.py
│   │   ├── generator_output.py
│   │   └── verifier_output.py
│   ├── nodes/
│   │   ├── __init__.py
│   │   ├── main_node.py
│   │   ├── analyser.py
│   │   ├── doc_generator.py
│   │   ├── verifier.py
│   │   └── hearing_prep.py
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── parser.py
│   │   ├── rag.py
│   │   ├── limitation.py
│   │   ├── template_filler.py
│   │   └── state_io.py
│   ├── graph/
│   │   ├── __init__.py
│   │   └── build_graph.py
│   ├── prompts/
│   │   ├── __init__.py
│   │   ├── main_node_prompt.py
│   │   ├── analyser_prompt.py
│   │   ├── doc_generator_prompt.py
│   │   ├── verifier_prompt.py
│   │   └── hearing_prep_prompt.py
│   └── ingest/
│       ├── __init__.py
│       └── ingest_corpus.py
└── tests/
    ├── __init__.py
    └── eval_set.json
```

---

## Section E — Build Order (follow strictly)

Build in this order. Each step depends on the previous. Do not skip ahead.

### Step 1 — `config.py`

Create `config.py` at project root. It must:
- Load `.env` via `python-dotenv`
- Expose constants: `GROQ_API_KEY`, `GOOGLE_API_KEY`, `MAIN_MODEL`, `ANALYSER_MODEL`, `GENERATOR_MODEL`, `VERIFIER_MODEL`, `HEARING_PREP_MODEL`, `EMBEDDING_MODEL`, `CHROMA_DIR`, `SQLITE_PATH`, `DATA_DIR`, `TEMPLATE_DIR`, `CHECKLIST_DIR`
- Validate at import time that GROQ_API_KEY and GOOGLE_API_KEY are non-empty; raise a clear error with instructions if missing
- Compute project root as the directory containing `config.py`; resolve all paths relative to it

### Step 2 — `src/tools/parser.py`

Create the PDF parser. Function signature:

```python
def parse_pdf(file_path: str) -> str:
 """Extract text from a PDF using PyMuPDF. Returns plain text with page breaks marked as '\n\n--- Page N ---\n\n'. Raises FileNotFoundError or ValueError on failures."""
```

Handle digital PDFs only. If extraction returns empty text, raise `ValueError("PDF appears to be scanned or empty — OCR not supported in v1")`.

### Step 3 — `src/tools/rag.py`

Create the RAG retriever. Use ChromaDB persistent client at `CHROMA_DIR`. Use Google `text-embedding-004` for embeddings via `google-generativeai`.

Implement these functions:

```python
def get_chroma_client():
 """Return a persistent ChromaDB client at CHROMA_DIR."""

def get_or_create_collection(name: str = "legal_corpus"):
 """Return the legal_corpus collection, creating if absent."""

def embed(texts: list[str]) -> list[list[float]]:
 """Embed a list of texts via Google text-embedding-004. Batch size 100 max. Handle the 1500/day rate limit gracefully — log and sleep on 429."""

def retrieve(query: str, k: int = 5, filter_dict: dict | None = None) -> list[dict]:
 """Return top-k chunks. Each result: {text, source, section, score}. The 'source' field is the human-readable file or act name; 'section' is the section/article reference if extractable."""
```

Chunking strategy for ingestion: split each PDF into chunks of ~600 tokens with 80-token overlap. Try to split on section boundaries (heuristic: lines starting with "Section ", "Sec.", "Article ", or numeric headings). Store as Chroma documents with metadata: `source` (file name), `chunk_id`, and optionally `section` if detectable.

### Step 4 — `src/ingest/ingest_corpus.py`

One-time ingestion script. When run as `python -m src.ingest.ingest_corpus`:

1. Walk `data/bare_acts/` and `data/sc_judgments/`, collect all `.pdf` files
2. For each PDF: parse text, chunk it, embed chunks in batches, insert into ChromaDB collection `legal_corpus`
3. Print progress: file name, chunk count, total time
4. Skip files already ingested (check by deterministic chunk_id derived from file name + chunk index)
5. At end, print: total documents, total chunks, total tokens approximate

### Step 5 — `src/models/`

Create Pydantic v2 models.

**`case.py`** — SQLModel classes for Case, Event, Attachment, Deadline (matching schema in B.4). Include enum classes for case_type, user_role, procedural_stage, status, event_type, source, kind. Use `Field` for defaults and `JSON`/`Text` types where appropriate.

**`analyser_output.py`** — Pydantic model:
```python
class Citation(BaseModel):
 source: str # e.g., "Negotiable Instruments Act 1881"
 section: str | None # e.g., "Section 138"
 quoted_text: str # short quoted snippet
 chunk_id: str # internal reference

class RecommendedAction(BaseModel):
 action_type: Literal["update_posture", "add_event", "add_deadline", "generate_draft", "trigger_handoff", "request_user_input", "no_action"]
 details: dict # action-specific payload
 needs_confirmation: bool
 reasoning: str

class AnalyserOutput(BaseModel):
 observations: list[str]
 recommended_actions: list[RecommendedAction]
 handoff_recommended: bool
 handoff_reason: str | None
 citations: list[Citation]
 confidence: Literal["low", "medium", "high"]
```

**`generator_output.py`** — Pydantic model with: `rendered_draft: str`, `template_used: str`, `key_facts_used: dict`, `citations: list[Citation]`.

**`verifier_output.py`** — Pydantic model with: `passed: bool`, `missing_items: list[str]`, `suggestions: list[str]`, `confidence: str`.

### Step 6 — `src/tools/state_io.py`

SQLite read/write helpers. Implement:

```python
def init_db(): """Create tables if not exist. Called on app start."""
def get_engine(): """Return SQLModel engine."""
def create_case(case_data: dict, status: str = "active") -> str: """Returns case_id."""
def get_case(case_id: str) -> dict | None
def list_cases(status: str = "active") -> list[dict]
def update_case(case_id: str, fields: dict) -> None
def add_event(case_id: str, event: dict) -> str
def add_attachment(case_id: str, attachment: dict) -> str
def add_deadline(case_id: str, deadline: dict) -> str
def list_upcoming(within_hours: int = 48) -> list[dict]: """For home view — returns list of {case_id, title, kind: 'hearing'|'deadline', date, description}."""
```

All write operations are called only by the Main Node.

### Step 7 — `src/tools/limitation.py`

Pure Python. Hardcoded table:

```python
LIMITATION_TABLE = {
 "138_notice_demand": {"days": 15, "source": "NI Act 1881, Section 138 proviso (b)"},
 "138_complaint_filing": {"days": 30, "source": "NI Act 1881, Section 142(b) — within one month from cause of action"},
 "set_aside_ex_parte": {"days": 30, "source": "Limitation Act 1963, Article 123"},
 "civil_appeal_district": {"days": 30, "source": "Limitation Act 1963, Article 116"},
 "civil_appeal_high_court": {"days": 90, "source": "Limitation Act 1963, Article 116"},
 "money_recovery_suit": {"days": 1095, "source": "Limitation Act 1963, Article 18 — 3 years"},
 "consumer_complaint": {"days": 730, "source": "Consumer Protection Act 2019, Section 69 — 2 years"},
 "rti_first_appeal": {"days": 30, "source": "RTI Act 2005, Section 19(1)"},
 "rti_second_appeal": {"days": 90, "source": "RTI Act 2005, Section 19(3)"},
 "written_statement": {"days": 30, "source": "CPC 1908, Order VIII Rule 1 — extendable to 90 days"},
}
```

Function:
```python
def calculate(action_type: str, cause_of_action_date: date) -> dict:
 """Return {limitation_days, deadline_date, days_remaining, source} or raise KeyError if action_type unknown."""
```

### Step 8 — `src/tools/template_filler.py`

Wrapper around Jinja2. Loader points to `data/templates/`. Function:

```python
def render_template(template_name: str, context: dict) -> str:
 """Load template_name (e.g., 's138_notice') from data/templates/, render with context, return string."""

def load_checklist(template_name: str) -> dict:
 """Load corresponding YAML checklist from data/checklists/."""
```

### Step 9 — `data/templates/` (you create these files)

Create these six Jinja templates. Each must include all statutory requirements per the bare acts. Use placeholders in `{{ snake_case }}`. Before writing each template, query the bare acts in your head — what does NI Act 138 require in a notice, what does CPC Order 9 Rule 13 require in a set-aside application, etc. Use simple, clear English; include both English and a placeholder for Hindi/Marathi version where relevant.

**`s138_notice.j2`** — Demand notice under Section 138 NI Act. Must include: sender name and address, recipient name and address, cheque number, cheque amount, cheque date, drawee bank, dishonour date, reason for dishonour from memo, demand for payment within 15 days, statement that failure to pay will lead to filing of complaint under Section 138.

**`s138_complaint.j2`** — Criminal complaint under Section 138. Must include: court of magistrate, complainant details, accused details, facts of cheque issue, dishonour memo reference, notice issuance and service, non-payment within 15 days, prayer for taking cognizance under Section 138, list of documents.

**`adjournment_application.j2`** — Application seeking adjournment of hearing. Must include: court, case number and parties, current hearing date, reason for adjournment (placeholder), prayer for new date, undertaking to attend on next date.

**`set_aside_order9_rule13.j2`** — Application under Order 9 Rule 13 CPC to set aside ex-parte order. Must include: court, case number, date of ex-parte order, reason for non-appearance, prayer to set aside, supporting affidavit reference.

**`nalsa_form_a.j2`** — Application for free legal aid under Legal Services Authorities Act. Must include: applicant name, address, age, occupation, annual income, eligibility category (under Section 12 LSA Act — SC/ST, woman, child, disabled, mass disaster victim, industrial workman, custody, low income), nature of case, court, opposite party, prima facie case statement, declaration.

**`rti_first_appeal.j2`** — First appeal under Section 19(1) RTI Act. Must include: name of appellant, original RTI request date and details, PIO's response or non-response, grounds of appeal, prayer.

### Step 10 — `data/checklists/` (you create these files)

One YAML per template above, listing statutory requirements that the Verifier must check. Format:

```yaml
template: s138_notice
required_items:
 - id: cheque_details
 description: "Cheque number, date, and amount must be present"
 - id: drawee_bank
 description: "Drawee bank name must be present"
 - id: dishonour_reason
 description: "Reason for dishonour from memo must be stated"
 - id: demand_15_days
 description: "Demand for payment within 15 days must be made"
 - id: statutory_warning
 description: "Statement that failure leads to Section 138 complaint"
 - id: sender_address
 description: "Sender's full address must be present"
 - id: recipient_address
 description: "Recipient's full address must be present"
 - id: notice_date
 description: "Notice must be dated"
```

Create equivalent YAMLs for the other five templates.

### Step 11 — `src/prompts/` (you create these files)

One file per LLM node containing its system prompt as a Python string constant. Each prompt must:

- State the node's role and constraints
- Specify the structured output schema (refer to Pydantic models)
- List the hard constraints from Section A.2 that apply to that node
- Include 1–2 brief examples of the expected output format

**`analyser_prompt.py`** — System prompt instructs the model to act as a legal procedure analyst (NOT a lawyer giving advice). It receives case state, user message, parsed document, and RAG retrievals; it returns the AnalyserOutput schema. Must explicitly forbid: outcome predictions, strategic advice, content not grounded in retrievals. Must require: every observation tied to either user input, document text, or a citation; handoff_recommended set to true when matter requires substantive legal judgment.

**`main_node_prompt.py`** — System prompt instructs the model to act as the orchestrator and user-facing voice of Court Companion. Receives Analyser output and decides what to confirm vs auto-apply, drafts the final user reply in plain language with citation chips. Must use a warm, clear tone suitable for non-lawyers. Must always offer the user a clear next action.

**`doc_generator_prompt.py`** — System prompt instructs the model to act as a careful legal drafter. Receives template, key facts, RAG retrievals on statutory requirements. Returns the rendered draft. Must not invent facts not in the input; must mark unfilled placeholders with `[TO BE FILLED: <description>]` rather than hallucinating.

**`verifier_prompt.py`** — System prompt instructs the model to act as an independent reviewer. Receives the draft and the YAML checklist. Returns pass/fail with specific missing items. Must be strict: missing or vague content fails.

**`hearing_prep_prompt.py`** — System prompt instructs the model to act as a procedural orientation guide for the day before a hearing. Receives case state. Returns a one-page markdown brief.

### Step 12 — `src/nodes/`

Implement each node as a function with signature:

```python
def node_name(state: GraphState) -> dict:
 """Returns partial state update."""
```

`GraphState` is a TypedDict defined in `src/graph/build_graph.py` containing the running data flow per turn.

**`analyser.py`** — Calls Groq with ANALYSER_MODEL, parses JSON response into `AnalyserOutput`, returns `{"analyser_output": output}`.

**`main_node.py`** — The largest file. Handles intent classification, RAG retrieval call, Analyser invocation, decision logic for confirmations, calls to other nodes, state writes, final reply composition. Returns `{"final_reply": str, "citations": list, "ui_chips": list}`.

**`doc_generator.py`** — Loads template, queries RAG for statutory requirements, calls Groq with GENERATOR_MODEL, returns `{"generated_draft": GeneratorOutput}`.

**`verifier.py`** — Loads checklist, calls Groq with VERIFIER_MODEL, returns `{"verifier_output": VerifierOutput}`.

**`hearing_prep.py`** — Reads case state, calls Groq with HEARING_PREP_MODEL, returns `{"hearing_brief": str}`.

All nodes use the Groq client from `groq` SDK. Use `response_format={"type": "json_object"}` where the model supports it; otherwise instruct the model in the prompt to return strict JSON and parse with try/except + retry once.

### Step 13 — `src/graph/build_graph.py`

Define `GraphState` TypedDict and build the LangGraph StateGraph. Conditional edges from Main Node to Generator+Verifier (when draft requested), to Hearing Prep (when triggered). Compile and export `graph` (the runnable).

```python
class GraphState(TypedDict):
 user_message: str
 uploaded_file_path: str | None
 parsed_text: str | None
 case_id: str | None
 case_state: dict | None
 retrievals: list[dict]
 analyser_output: AnalyserOutput | None
 needs_draft: bool
 draft_template: str | None
 generated_draft: GeneratorOutput | None
 verifier_output: VerifierOutput | None
 needs_hearing_prep: bool
 hearing_brief: str | None
 final_reply: str
 citations: list
 ui_chips: list
```

The Main Node sets flags (`needs_draft`, `needs_hearing_prep`) based on Analyser output; conditional edges route accordingly.

### Step 14 — `app.py` (Streamlit UI)

Single-page Streamlit app. Layout:

**Top of page:** "Urgent in next 48 hours" panel — pulls from `state_io.list_upcoming(48)`. Each item is a card showing case title, date, kind, click-to-open.

**Sidebar:** Five sections as radio/buttons — Active Cases, Pre-Case, Calendar, Alerts, General Info. Switching changes the main panel.

**Main panel (Active Cases view):** List of cases. Click a case → detail view showing posture, timeline, documents, drafts, hearing brief, and a per-case mini-chat.

**Main panel (chat — default view):** Streamlit chat interface. User types or uploads PDF. On submit:
1. Save uploaded PDF to a temp path
2. Build initial GraphState
3. Invoke `graph.invoke(state)`
4. Render `final_reply` as assistant message
5. Below the message, render citation chips (clickable expandable to show retrieved chunk text)
6. Render any `ui_chips` (confirmation prompts) as buttons that, when clicked, call back into the graph with a "user confirms X" message

**Calendar view:** simple table of upcoming hearings + deadlines, sorted by date.

**Alerts view:** list of cases with `handoff_recommended=True`, showing the reason and the DLSA contact.

**General Info view:** a free-form chat that does not attach to any case (case_id stays null).

Streamlit session state holds the chat history per case and the global chat. Keep it simple — no fancy components.

### Step 15 — `tests/eval_set.json`

Create a JSON file with ~20 procedural Q&A pairs. Each entry:
```json
{
 "id": "q1",
 "question": "If the accused doesn't appear after summons in a Section 138 case, what happens?",
 "expected_keywords": ["non-bailable warrant", "Section 87", "BNSS", "bailable warrant first"],
 "expected_citations": ["NI Act 1881", "BNSS 2023"]
}
```

Cover: 138 procedure, limitation periods, set-aside under Order 9 Rule 13, RTI first appeal timing, consumer complaint limitation, free legal aid eligibility, bail basics, written statement deadline. This is for the team's manual eval, not automated testing.

### Step 16 — Run order for the user

After build is complete, the user runs:
```bash
python -m src.ingest.ingest_corpus # one-time, populates ChromaDB
streamlit run app.py # starts the UI
```

The first run will create `db/courtcompanion.db` and `corpus/chroma_db/`.

---

## Section F — Demo Path (must work end-to-end)

Build verification: this exact flow must work without errors at the end.

1. User opens app at `streamlit run app.py`
2. Home view shows empty state ("No active cases yet")
3. User goes to chat, types: "I received a cheque bounce notice today. The cheque was for ₹50,000 from Sharma. It bounced because of insufficient funds. The notice gives me 15 days."
4. System creates a Pre-Case (status=pre_case), classifies as s138, adds the user as accused/defendant, computes 15-day deadline using Limitation Calculator, asks user to confirm details
5. User confirms
6. System moves to Active Case OR keeps as Pre-Case (since it's a notice, not yet a complaint — keep as Pre-Case)
7. User: "What should I do?"
8. Analyser returns options: pay within 15 days, send a reply notice, prepare to defend if complaint filed; cites Section 138 NI Act
9. User: "Generate a reply notice saying I disputed the amount"
10. Document Generator produces draft → Verifier checks → user sees draft with citation chips
11. User: "What if a complaint is filed and I miss the date?"
12. System explains Order 9 Rule 13, offers to draft set-aside application, notes 30-day limitation
13. User: "I think I need a lawyer"
14. System sets handoff_recommended=true, generates NALSA Form A draft pre-filled, surfaces nearest DLSA contact (use a hardcoded Mumbai DLSA contact for demo)

Every system response in this flow must include citations.

---

## Section G — Error Handling and Logging

- Wrap every Groq API call in try/except. On failure: log, retry once with backoff, then return a graceful error to the user ("I had trouble processing that — please try again or rephrase").
- Log all node calls to `logs/run.log` with timestamp, node name, input summary, output summary, latency.
- For PDF parsing failures, the Main Node tells the user the PDF couldn't be read and asks them to type the contents instead.
- For RAG returning no relevant chunks, the Analyser is instructed to say "I don't have authoritative information on this — recommending consultation with legal aid" and set handoff_recommended=true.

---

## Section H — Critical Reminders Before You Start Coding

1. **Read this entire document first.** Do not start implementing until you have an internal map of all 16 steps.
2. **Build in the specified order.** Step 7 (limitation table) must exist before Step 12 (nodes) reference it.
3. **Do not deviate from file names or field names.** They are referenced throughout.
4. **Ask the user before you skip any step.** If something seems unimplementable, surface it; do not silently substitute.
5. **The Analyser is one node, not five.** Resist the urge to split it into sub-nodes.
6. **Test the end-to-end flow at the end of Step 14**, before polishing. A working ugly demo beats a broken pretty one.
7. **Citations are non-negotiable.** Every legal claim must be grounded in a retrieved chunk, attached as a Citation object.
8. **The Main Node is the only node that writes to SQLite.** Other nodes only read or return data.
9. **Use `response_format={"type": "json_object"}` for structured outputs** wherever the Groq model supports it. Otherwise, instruct the model in the prompt to return strict JSON and parse with try/except + one retry.
10. **The user has 8 PDFs of bare acts plus 2 SC judgments already in `data/`.** The ingest script must handle whatever file names exist there — do not hardcode file names.

---

## Section I — Definition of Done

Build is complete when all of the following are true:

- [ ] All files in Section D exist and are non-empty
- [ ] `python -m src.ingest.ingest_corpus` runs and reports >100 chunks ingested
- [ ] `streamlit run app.py` launches without errors
- [ ] Demo path in Section F works end-to-end
- [ ] At least one citation chip is visible and expandable in the demo
- [ ] At least one document draft is generated and verified successfully
- [ ] At least one handoff is triggered with NALSA Form A pre-filled
- [ ] No node other than Main Node writes to SQLite
- [ ] All five LLM nodes use the model identifiers from `.env`

When all of the above are true, report to the user that the build is complete and provide a brief summary of what was built.

---

End of build instructions. Begin with Step 1.