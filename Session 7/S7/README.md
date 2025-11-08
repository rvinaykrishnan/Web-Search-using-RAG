# RAG Agent System - Architecture & Data Flow

## Overview

This is a **Retrieval Augmented Generation (RAG)** system that combines document search, memory management, and tool execution capabilities to answer user queries intelligently. The system uses a modular architecture with separate components for perception, decision-making, memory, and action execution.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         User Query Input                          │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                               ▼
                    ┌────────────────────┐
                    │   Agent (Main Loop) │
                    └──────────┬─────────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        │                      │                         │
        ▼                      ▼                         ▼
┌──────────────┐      ┌──────────────┐         ┌──────────────┐
│  Perception  │      │   Memory     │         │   Decision   │
│  Extraction  │      │   Manager    │         │   Planning   │
└──────┬───────┘      └──────┬───────┘         └──────┬───────┘
       │                     │                        │
       │  Intent/Entities    │  Retrieved Memories   │  Plan
       │  Tool Hints         │                        │
       └─────────────────────┴────────────────────────┘
                               │
                               ▼
                    ┌────────────────────┐
                    │   Action Execution  │
                    │   (Tool Calls)      │
                    └──────────┬─────────┘
                               │
                               ▼
                    ┌────────────────────┐
                    │   MCP Server       │
                    │   (example3.py)     │
                    └──────────┬─────────┘
                               │
        ┌──────────────────────┼──────────────────────┐
        │                      │                       │
        ▼                      ▼                       ▼
┌──────────────┐      ┌──────────────┐       ┌──────────────┐
│  Document    │      │  Calculator  │       │  Other Tools │
│  Search      │      │  Tools       │       │              │
│  (FAISS)     │      │              │       │              │
└──────────────┘      └──────────────┘       └──────────────┘
        │
        ▼
┌──────────────┐
│  Ollama       │
│  Embeddings   │
│  (nomic-embed)│
└──────────────┘
```

## System Components

### 1. **Agent** (`agent.py`)
The main orchestrator that coordinates all components.

**Responsibilities:**
- Manages the execution loop (max 3 steps)
- Connects to MCP server via stdio
- Coordinates Perception → Memory → Decision → Action flow
- Handles session management and memory storage

**Key Features:**
- Async/await pattern for concurrent operations
- Session-based memory isolation
- Error handling and logging

### 2. **Perception** (`perception.py`)
Extracts structured information from user queries using LLM.

**Responsibilities:**
- Intent extraction: What does the user want?
- Entity extraction: Key names, values, keywords
- Tool hinting: Which tool might be useful?

**Technology:**
- Google Gemini 2.0 Flash for structured extraction
- Returns `PerceptionResult` with intent, entities, and tool hints

**Example:**
```
Input: "Find ASCII values of INDIA"
Output: {
  intent: "Convert string to ASCII values",
  entities: ["INDIA", "ASCII"],
  tool_hint: "strings_to_chars_to_int"
}
```

### 3. **Memory** (`memory.py`)
Manages episodic memory using vector search.

**Responsibilities:**
- Stores tool execution results and user queries
- Retrieves relevant past experiences using semantic search
- Maintains session-based memory isolation

**Technology:**
- FAISS for vector similarity search
- Ollama embeddings (nomic-embed-text) for semantic encoding
- In-memory storage with optional persistence

**Memory Types:**
- `tool_output`: Results from tool executions
- `fact`: Stored facts
- `query`: User queries
- `preference`: User preferences

### 4. **Decision** (`decision.py`)
Generates execution plans using LLM reasoning.

**Responsibilities:**
- Analyzes perception and retrieved memories
- Decides whether to call a tool or provide final answer
- Formats tool calls in `FUNCTION_CALL: tool_name|param=value` format

**Technology:**
- Google Gemini 2.0 Flash for reasoning
- Structured output parsing (FUNCTION_CALL or FINAL_ANSWER)

**Output Format:**
- `FUNCTION_CALL: tool_name|param1=value1|param2=value2`
- `FINAL_ANSWER: [answer text]`

### 5. **Action** (`action.py`)
Executes tool calls via MCP protocol.

**Responsibilities:**
- Parses FUNCTION_CALL strings
- Maps tool names to MCP tools
- Executes tool calls and formats results
- Returns structured `ToolCallResult`

**Features:**
- Nested parameter handling (e.g., `input.string=INDIA`)
- Type conversion (strings, numbers, lists)
- Error handling and logging

### 6. **MCP Server** (`example3.py`)
Exposes tools via Model Context Protocol (MCP).

**Available Tools:**

#### Document Search
- `search_documents(query: str)`: Searches indexed documents using FAISS
  - Uses semantic similarity search
  - Returns top 5 relevant chunks with source metadata

#### Calculator Tools
- `add(a, b)`, `subtract(a, b)`, `multiply(a, b)`, `divide(a, b)`
- `sqrt(a)`, `power(a, b)`, `cbrt(a)`, `factorial(a)`
- `log(a)`, `sin(a)`, `cos(a)`, `tan(a)`
- `remainder(a, b)`, `mine(a, b)`

#### String Processing
- `strings_to_chars_to_int(input.string)`: Converts string to ASCII values
- `int_list_to_exponential_sum(input.int_list)`: Sum of exponentials

#### Other Tools
- `fibonacci_numbers(n)`: Returns first n Fibonacci numbers
- `create_thumbnail(image_path)`: Creates image thumbnails

**Document Indexing:**
- Processes documents in `documents/` folder
- Uses MarkItDown for format conversion (PDF, DOCX, etc.)
- Chunks text (256 words, 40 overlap)
- Creates FAISS vector index
- Caches embeddings for unchanged files

### 7. **External Services**

#### Ollama Server
- **Purpose**: Embedding generation
- **Model**: `nomic-embed-text`
- **API**: `http://localhost:11434/api/embeddings`
- **Features**:
  - Text truncation (max 2000 chars) to prevent context length errors
  - Automatic retry with shorter text on 500 errors
  - 768-dimensional embeddings

#### Google Gemini
- **Purpose**: LLM reasoning for perception and decision
- **Model**: `gemini-2.0-flash`
- **Usage**: Intent extraction and plan generation

## Data Flow

### Step-by-Step Execution Flow

```
1. User Input
   │
   ▼
2. Agent receives query
   │
   ▼
3. PERCEPTION PHASE
   ├─→ Send to Gemini LLM
   ├─→ Extract: intent, entities, tool_hints
   └─→ Return PerceptionResult
   │
   ▼
4. MEMORY PHASE
   ├─→ Convert query to embedding (Ollama)
   ├─→ Search FAISS index for similar memories
   ├─→ Retrieve top-k relevant memories
   └─→ Return MemoryItems
   │
   ▼
5. DECISION PHASE
   ├─→ Combine: Perception + Memories + Tool Descriptions
   ├─→ Send to Gemini LLM for reasoning
   ├─→ Generate: FUNCTION_CALL or FINAL_ANSWER
   └─→ Return plan string
   │
   ├─→ If FINAL_ANSWER: Return result to user
   │
   └─→ If FUNCTION_CALL:
       │
       ▼
6. ACTION PHASE
   ├─→ Parse FUNCTION_CALL string
   ├─→ Map tool name to MCP tool
   ├─→ Execute tool via MCP session
   │   │
   │   ├─→ If search_documents:
   │   │   ├─→ Convert query to embedding
   │   │   ├─→ Search FAISS document index
   │   │   └─→ Return top-5 chunks
   │   │
   │   └─→ If calculator/other tool:
   │       └─→ Execute directly
   │
   └─→ Return ToolCallResult
       │
       ▼
7. MEMORY STORAGE
   ├─→ Store tool execution in memory
   ├─→ Convert result text to embedding
   └─→ Add to FAISS index
       │
       ▼
8. LOOP BACK
   ├─→ Update user_input with previous result
   ├─→ Increment step counter
   └─→ Return to step 3 (max 3 iterations)
```

### Document Indexing Flow

```
1. Document Added to documents/ folder
   │
   ▼
2. process_documents() triggered
   │
   ▼
3. For each document:
   ├─→ Check file hash (skip if unchanged)
   ├─→ Convert to Markdown (MarkItDown)
   ├─→ Chunk text (256 words, 40 overlap)
   │
   ▼
4. For each chunk:
   ├─→ Get embedding (Ollama)
   ├─→ Add to FAISS index
   └─→ Store metadata (doc, chunk_id, text)
   │
   ▼
5. Save Index
   ├─→ FAISS index → faiss_index/index.bin
   ├─→ Metadata → faiss_index/metadata.json
   └─→ Cache → faiss_index/doc_index_cache.json
```

## Key Technologies

### Core Libraries
- **MCP (Model Context Protocol)**: Tool execution framework
- **FAISS**: Vector similarity search for documents and memory
- **Google Gemini**: LLM for reasoning and extraction
- **Ollama**: Local embedding generation
- **MarkItDown**: Document format conversion
- **Pydantic**: Data validation and models

### Data Structures

#### MemoryItem
```python
{
  text: str,
  type: "tool_output" | "fact" | "query" | "preference",
  timestamp: ISO string,
  tool_name: Optional[str],
  user_query: Optional[str],
  tags: List[str],
  session_id: Optional[str]
}
```

#### PerceptionResult
```python
{
  user_input: str,
  intent: Optional[str],
  entities: List[str],
  tool_hint: Optional[str]
}
```

#### ToolCallResult
```python
{
  tool_name: str,
  arguments: Dict[str, Any],
  result: Union[str, list, dict],
  raw_response: Any
}
```

## Configuration

### Environment Variables
- `GEMINI_API_KEY`: Required for Google Gemini API access

### Constants
- `MAX_STEPS`: 3 (maximum agent iterations)
- `CHUNK_SIZE`: 256 words
- `CHUNK_OVERLAP`: 40 words
- `MAX_EMBEDDING_LENGTH`: 2000 characters
- `EMBED_MODEL`: "nomic-embed-text"
- `EMBED_DIMENSION`: 768

## Setup & Usage

### Prerequisites
1. **Ollama Server**: Must be running on `localhost:11434`
   ```bash
   ollama serve
   ollama pull nomic-embed-text
   ```

2. **Python Dependencies**: Install via `uv` or `pip`
   ```bash
   uv sync  # or pip install -r requirements.txt
   ```

3. **Environment Setup**:
   ```bash
   export GEMINI_API_KEY="your-api-key"
   # or create .env file with GEMINI_API_KEY=your-api-key
   ```

### Running the Agent

1. **Start Ollama** (if not running):
   ```bash
   ollama serve
   ```

2. **Run the Agent**:
   ```bash
   python agent.py
   ```

3. **Enter your query** when prompted:
   ```
   🧑 What do you want to solve today? → 
   ```

### Example Queries

- **Document Search**: "How much Anmol singh paid for his DLF apartment via Capbridge?"
- **Mathematical**: "Find the ASCII values of characters in INDIA and return sum of exponentials"
- **Combined**: "What is the relationship between Gensol and Go-Auto?"

### MCP Server Development

To run MCP server in development mode:
```bash
python example3.py dev
```

## Error Handling

### Embedding Errors
- **Context Length Exceeded**: Automatically truncates text to 2000 chars
- **500 Server Error**: Retries with progressively shorter text (1000 → 500 chars)
- **Empty Embeddings**: Returns zero vector fallback

### Agent Errors
- **Tool Not Found**: Raises ValueError with helpful message
- **Parse Errors**: Logs error and returns default response
- **Max Steps Reached**: Automatically terminates loop

## Performance Considerations

### Optimizations
1. **Document Caching**: Files are only re-indexed if hash changes
2. **Embedding Caching**: Reuses embeddings for unchanged documents
3. **Chunk Overlap**: 40-word overlap prevents context loss
4. **Text Truncation**: Prevents embedding API failures

### Limitations
- **Max Text Length**: 2000 characters per embedding (conservative limit)
- **Max Steps**: 3 iterations (configurable)
- **Memory**: In-memory storage (no persistence across restarts)
- **FAISS**: L2 distance search (may need tuning for large datasets)

## Future Enhancements

- [ ] Persistent memory storage (database)
- [ ] Configurable chunk sizes per document type
- [ ] Multi-modal support (images, audio)
- [ ] Streaming responses
- [ ] Advanced memory pruning strategies
- [ ] Vector database integration (Pinecone, Weaviate)
- [ ] Support for more document formats
- [ ] Batch processing for large document sets

## Troubleshooting

### Common Issues

1. **500 Error from Ollama**:
   - Check if Ollama is running: `curl http://localhost:11434/api/tags`
   - Verify model is installed: `ollama list`
   - Restart Ollama server

2. **MCP Connection Failed**:
   - Check `example3.py` path in `agent.py`
   - Verify Python environment has MCP installed

3. **Gemini API Errors**:
   - Verify `GEMINI_API_KEY` is set
   - Check API quota/limits

4. **Document Not Indexed**:
   - Check file is in `documents/` folder
   - Verify file format is supported
   - Check `faiss_index/` folder permissions

## License

This project is part of an educational course on RAG systems.

