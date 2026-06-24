# AI Engineering Concepts

Personal knowledge base — concepts, decisions, and insights accumulated while
learning RAG and agentic AI patterns.

---
## LLM Fundamentals

### Token
A token is the unit of text an LLM processes — roughly ¾ of a word, or ~4 characters of common English (so 100 tokens ≈ 75 words). "Hello" is typically one token; "I'm" splits into "I" and "m". Try it: https://platform.openai.com/tokenizer

LLMs don't read words — they have a fixed vocabulary of ~100K tokens (words, syllables, letters). A tokenizer chops input text into these pieces and maps each to an ID. Rare words or typos just get built from smaller letter/syllable pieces, like Legos.

Cost is calculated from input + output tokens, with output tokens typically costing more — so an architecture that generates verbose intermediate reasoning has a different cost profile than one producing terse structured output.

### Embeddings, Weights, and Parameters

How these three relate, from smallest to largest:

- **Token** — a piece of text (word/sub-word), represented as an integer ID.
- **Embedding** — a vector of numbers (e.g. 4096 floats) assigned to each token ID. It's the model's learned representation of that token's meaning. The full set of embeddings is just one big lookup table — one row per vocabulary token.
- **Weights / parameters** — the embedding table is *one piece* of the model's weights, but most of the weights live in the transformer layers (attention + feed-forward) that sit between the embedding lookup and the final prediction. "Weights" and "parameters" are the same thing — the billions of tunable numbers, learned during training, that encode everything the model "knows" (grammar, facts, reasoning patterns).

**At inference**, the flow is: token IDs → look up embeddings → pass through transformer layers (the bulk of the weights, doing attention + computation) → predict the next token's probabilities.

**Training vs. loading:** during training, supercomputers adjust these billions of numbers over weeks/months until they converge. Once training finishes, the entire grid of weights is saved to disk as a file (the "model weights" you download). Loading a model means reading that file into RAM/VRAM — the numbers themselves don't change after that (unless you fine-tune).

**Model size vs. dataset:** a 7B-parameter model and a 70B-parameter model can be trained on the *same* dataset; model size and dataset size are independent. Think of the dataset as a fixed encyclopedia, the 7B model as a small notebook, and the 70B model as a large filing cabinet, both summarizing the same encyclopedia. The 70B model has 10x more "slots" to store nuance, rare facts, and finer-grained patterns, which is generally why it performs better, even when reading identical training data.


### Context Window
Context window is like the model's working memory — everything it can "see" at once when generating a response. It includes the system prompt, conversation history, any documents you inject, tool results, and the response being generated. Everything counts against the same limit.

A 200K token context window (Claude) sounds large until you realize a 50-page document is roughly 40K tokens, a long conversation history accumulates fast, and every tool call result gets appended to the context. 

Issues with large context windows:
- "lost in the middle" problem — models attend well to content at the beginning and end of a long context but tend to miss information buried in the middle. A 150K token context doesn't mean 150K tokens of equally-weighted information. This is why chunking and retrieval strategies matter even when content technically fits.
- Context window cost scales with every token in and out. A naive implementation that stuffs the full conversation history into every call gets expensive fast at scale. Strategies to reduce the cost:
  - summarizing conversation history
  - evicting stale information
  - dynamically retrieving just the relevant slice for each task — this is what RAG and knowledge-graph/retrieval layers do (see below)

### Temperature
Temperature controls how deterministic vs. creative the model's outputs are. At temperature 0 the model always picks the highest-probability next token — fully deterministic, same output every time. At temperature 1 it samples more broadly, producing varied and creative outputs. Above 1 outputs become increasingly random and often incoherent.

For Compliance checking, code generation, structured data extraction, classification temperature should be 0 or very low (0.1-0.2). You want the same answer every time, you want the most probable correct answer, and creativity is a bug not a feature. 

Creative writing, brainstorming, generating diverse options, conversational responses — these benefit from higher temperature (0.7-1.0) to avoid repetitive or formulaic outputs.


### Prompts

#### Prompt Caching

Prompt caching (a.k.a. context caching) lets a provider reuse the model's internal computation for parts of the prompt that don't change between calls, instead of reprocessing the full prompt from scratch every time.

**What's actually being cached:** Embedding lookups are trivial (a table lookup) and aren't the bottleneck — the expensive part is the transformer's attention computation across all tokens, which scales with context length. Prompt caching stores the intermediate attention activations ("KV cache") for a static prefix of the prompt. On a later call with the same prefix, the model skips recomputing attention for that part and only processes the new/changed tokens (e.g. the latest user message).

**How to use it:**
- Structure prompts so static content comes first and dynamic content comes last — e.g. system prompt + tool definitions + reference docs (static), then conversation history + user query (dynamic).
- The cache only helps if the prefix is byte-for-byte identical across calls. Changing a tool description or reordering tools invalidates the cache for everything after that point.
- Anthropic's prompt caching: cached tokens cost ~10% of normal input price, with a short TTL (~5 minutes, refreshed on each cache hit).

**When it matters:** agent loops with a large, unchanging tool list and system prompt (re-sent on every turn), RAG apps that pin a long reference document across a multi-turn conversation, or any workflow making repeated calls with a shared static prefix.

---

## RAG (Retrieval-Augmented Generation)

An LLM only "knows" what was in its training data, which is frozen at training time and doesn't include your private documents. If your knowledge base is small (depends on the model safe guess is around 200K tokens), you can just include the entire knowledge base in the prompt that you give the model with no need for RAAG or similar methods. 
For larger knowledge bases that don't fit within the context window, RAG is the typical soultion. RAG works by preprocessing a knowledge base using the following steps:
1. Break down the knowledge base (the "corpus" of documents) into smaller chunks of text, usually no more than a few hundred tokens.
2. Use an embedding model to convert these chunks into vector embeddings that encode meaning.
3. Store these embeddings in a vector database that allows for searching by semantic similarity.

At tuntime, when a user inputs a query, the vector database is used to find the most relevant chunks based on semantic similarity to the query. Then the most relevant chunks are added to the prompt sent to the generative model.


```
query ──► embed ──► vector DB (top-k by similarity) ──► [rerank] ──► LLM (context + encoded query) ──► answer
```

The retrieval side ("R") finds relevant text; the generation side ("G") asks the LLM to answer using only that text. Implemented end-to-end in `rfp-assistant-excel/`.

**Retrieval in our RFP pipeline**
When a user asks a question (e.g., "What were our company's Q3 sales figures?"), there are multiple ways to retrieve relevant information. Examples in this repo retrieves from an embedded vector database based n the semantic similarity to the query. 
Note: Most of the examples in this repo ingest the knowledge base at startup using the `multi-qa-mpnet-base-dot-v1` model and store them in ChromaDB `collection.add` call calculates the embeddings using the model configured as embedding function while created the collection (`multi-qa-mpnet-base-dot-v1` in our case) and then inserts into ChromaDB. You need to chunk your source data to calculate embedding. In rfp rag pipeline, each question and answer is a chunk so you won't see explicit chunking.

To find a match, the user's question must be embedded with the *same* model used to build the index — otherwise the vectors aren't comparable. You won't see an explicit call to do this: ChromaDB's `collection.query` method embeds the query for you internally before comparing it to the stored vectors.

This step (**Stage 1 — vector search**) retrieves the top-k matches and hands them to the reranker (**Stage 2 — cross-encoder**) to re-score.

Stage 1 provides **recall**: cheaply narrow thousands of documents down to a handful of candidates. Stage 2 provides **precision**: re-score just those candidates accurately. The two are used together because the cross-encoder alone is too slow to run against a whole knowledge base. The output of Stage 2 is what gets passed to the model as context.

**Augmentation**
Adding the retrieved content from retrieval stage to user prompt is augmentation.  

**Generation**
The LLM receives a giant prompt that basically says: "Based on these specific documents, answer the user's question." The model generates an answer grounded in that text. Adding more chunks into the context window increases the chances that you include the relevant information. However, more information can be distracting for models so there's a limit to this. 

### Chunking

Chunking is splitting a document into smaller pieces *before* calculate embedding. The embedding model has no opinion on chunk size or overlap; it just embeds whatever string it's handed. 

**Chunk size trade-off:**
- Too large → dilutes the chunk's embedding (mixes multiple topics into one vector, hurting retrieval precision) and risks exceeding the embedding model's input limit (silent truncation).
- Too small → loses surrounding context, so the chunk reads ambiguously in isolation (e.g. `return self.cache[key]` means nothing without the function it came from).

**Overlap:** repeating a small amount of text (e.g. the last 50 tokens) at the start of the next chunk, so information straddling a chunk boundary isn't lost entirely to one side.

**Common chunking strategies:**
- **Fixed-size character/token splitting** — simplest, ignores document structure. What `guide.ipynb`'s pre-chunked dataset uses (per its own description, "a basic character splitting mechanism").
- **Recursive splitting** — try paragraph/sentence boundaries first, fall back to raw character splitting only if a section is still too large (e.g. LangChain's `RecursiveCharacterTextSplitter`).
- **Structure-aware splitting** — chunk along natural document boundaries (markdown headers, function/class definitions, Q&A pairs) so each chunk is a coherent unit. `rfp-assistant-excel/` does this implicitly: each question-answer pair is one chunk, so there's no explicit splitting step at all.

**Contextual Retrieval — improving chunk quality without changing boundaries:** instead of embedding a chunk alone, prepend a short LLM-generated summary that situates it within its source document (e.g. "this chunk defines the `DiffExecutor` struct used to compare primary vs. secondary executor output") before embedding. This doesn't move chunk boundaries — it enriches what gets embedded, directly addressing the "chunk lacks context in isolation" failure mode of small chunks. See `guide.ipynb`'s `ContextualVectorDB`, which reduced retrieval failures by ~30-40% over naive chunking on its evaluation set.

### Vector Embeddings and Vector Databases

**Vector embedding** (in the RAG sense) is a list of numbers that represents the *meaning* of a chunk of text — e.g. `[0.12, -0.45, 0.78, ...]`. Chunks with similar meaning end up as numbers that are close together; unrelated chunks end up far apart. This is a different (though related) idea from the per-token embedding table in the *Embeddings, Weights, and Parameters* section above — that one maps individual tokens to vectors inside the model; this one maps a whole chunk/sentence/document to a single vector, produced by a separate embedding model (e.g. Voyage, OpenAI, Cohere) built specifically for search.

**Dimensions** — each number in that list is one dimension. A model that outputs 768 numbers per chunk is "768-dimensional." Think of dimensions as coordinates: 2 numbers (x, y) can only place a point on a flat map, but 768 numbers place a point in a much richer space with far more room to capture nuance about what the text means.

**How the number of dimensions affects result quality:**
- **More dimensions → more room to capture nuance.** A higher-dimensional model can represent finer distinctions — e.g. telling apart "bank" (financial institution) from "bank" (of a river), or separating two similar-sounding legal clauses that a smaller model might blur into "basically the same."
- **But bigger isn't free, and isn't always better.** More dimensions means bigger vectors to store (more disk/memory per chunk) and slower similarity comparisons at search time. Past a certain point you also hit diminishing returns: if the model wasn't trained well enough to put real information into all those extra numbers, you pay the storage/speed cost without a matching quality gain — the same size-vs-training-quality trade-off as the "model size vs. dataset" point above (more "slots" only help if there's enough signal to fill them with).
- **In this repo:** `multi-qa-mpnet-base-dot-v1` (used in `rfp-assistant-excel/`) outputs 768 dimensions; Voyage's `voyage-2` (used in `guide.ipynb`) outputs 1024. Going from a few hundred to ~1000 dimensions tends to noticeably improve retrieval; going from 1000 to a few thousand usually helps much less while still costing more to store and search.

**Vector database** — a database built around one core operation: "given this query vector, find the K stored vectors most similar to it" (nearest-neighbor search), rather than the exact-match/range queries a normal database handles. Similarity is typically cosine similarity or dot product — you've already seen this directly in `guide.ipynb`'s `VectorDB.search()`:
```python
similarities = np.dot(self.embeddings, query_embedding)
top_indices = np.argsort(similarities)[::-1][:k]
```
This scores every stored chunk against the query and keeps the top-k highest. That's fine for a few hundred/thousand vectors (as in `guide.ipynb`'s in-memory, pickle-based `VectorDB`), but comparing the query against *every single* stored vector ("brute-force search") gets slow once you have millions of chunks. Real vector databases (ChromaDB — used in `rfp-assistant-excel/` — plus Pinecone, Weaviate, FAISS, pgvector) solve this with an index (commonly an algorithm called HNSW) that finds near-matches quickly without checking every vector, trading a small amount of accuracy for a large amount of speed.

### How Similarity Search Works
Now, we have calculated the vectors for each chunk in the document or knowledge base and stored in the vector database and have also calculated the vector embeddding of the query, we need to find the text similar to the query from the knowledge base. Similarity search is the process of finding items in a database that are most similar to a query item, rather than looking for exact matches. In traditional databases, you search for exact words or numbers (e.g., WHERE id = 5). In AI and vector databases, similarity search compares the meaning or features of data. Similarity search relies on converting complex data into math.
```
[ Text / Image / Audio ] ───( Embedding Model )───> [ Vector: [0.15, -0.43, 0.88...] ]
```
- **Embedding:** An AI model turns data (text, images, audio) into a list of numbers called a vector.
- **Geometric Space:** These numbers represent coordinates. Items with similar meanings are placed close together in this mathematical space.
- **Distance Calculation:** The database measures the physical or angular distance between your query vector and the stored vectors. The closest ones are your results. Databases use specific mathematical formulas to calculate "closeness":
    - **Cosine Similarity:** Measures the angle between two vectors. It focuses on directional alignment rather than length. It is ideal for text search because document length does not skew the results.
    - **Euclidean Distance (L2):** Measures the straight-line distance between two points. It is highly sensitive to the magnitude of the numbers. It is best used when data size is strictly uniform.
    - **Dot Product:** Multiplies corresponding vector values and adds them up. It is incredibly fast and works best when your vectors are already normalized (scaled to a length of 1).

**Exact vs. Approximate Search**
As datasets grow to millions of vectors, comparing your query to every single item becomes too slow. Databases choose between two approaches:
k-NN (k-Nearest Neighbors): Compares the query to every single vector. It is 100% accurate but highly inefficient for large datasets.
ANN (Approximate Nearest Neighbors): Uses clever shortcuts, like grouping similar vectors into clusters or building a web-like graph (e.g., HNSW). It is ultra-fast (milliseconds) but introduces a tiny chance of missing the absolute perfect match.

### Score Thresholding / Gating (what to pass to model)

Don't always force-feed the LLM a context. Score the top reranked candidate(s) and only pass them as context if they clear a threshold; otherwise tell the user no good match was found rather than generating from a weak match. The reranker outputs a relevance score for each candidate — sometimes a raw logit (any real number, e.g. -5 to +5), sometimes normalized to 0–1 via sigmoid. Either way, the threshold lives on that scale, so it must be re-tuned whenever the reranker model changes.

### Challenges with RAG

- **Retrieval quality is the bottleneck** — chunking, embedding model choice, and reranking determine whether the right context even reaches the LLM. Bad retrieval → bad answer, regardless of model quality.
- **Context dilution** — too many chunks in the prompt buries the relevant one ("lost in the middle") and increases cost/latency.
- **Staleness** — the vector index must be rebuilt as source documents change; it's a snapshot, not live data.
- **Evaluation is hard** — retrieval quality (did we find the right chunks) and generation quality (did the model use them well) need separate metrics and a labeled golden set.
- **No multi-step reasoning** — classic RAG is single-shot retrieve-then-generate; it can't decide "look up X, then based on that look up Y."
- **"Answer only from context" is an instruction, not a guarantee** — the LLM can still drift or hallucinate.

### RAG vs MCP vs Tools — When to Use Which

These solve different problems and are commonly combined, not competing choices:

| | RAG | MCP / Tools |
|---|---|---|
| Best for | Unstructured knowledge (docs, past Q&A, policies) where semantic similarity is the only practical lookup | Structured or live data (databases, APIs, file systems) that can be queried precisely |
| How it answers | "Find text similar in meaning to the query" | "Run this exact function and get the exact result" |
| Freshness | Snapshot — index rebuilt periodically | Live — hits the source directly |
| Context size | Depends on chunking/reranking quality | Naturally small — fetch only what's needed for the query |

"Keep the context window small" is solved by **better retrieval** (smaller chunks, reranking, confidence gating), not by replacing RAG with tools — tools don't help when the knowledge is unstructured text with no precise query. For an RFP assistant, the realistic pattern is both: MCP/tools for "look up this client's contract terms in the database," RAG for "find similar answers we've given to this kind of question before."

---

## MCP (Model Context Protocol)

### What MCP Is

**MCP** is an open protocol (introduced by Anthropic, late 2024) that standardizes how LLM applications connect to external tools and data. Think of it as **USB-C for AI**: instead of every app writing custom glue code for every API, the API is wrapped once in an **MCP server**, and any **MCP client** (Claude Code, Claude Desktop, a Python script or any code connecting with server) can plug in and use it. I was confused about Claude Code, Claude Desktop etc. being the MCP client. What's the benefit of it? The benefit of using Claude Code as MCP client for your MCP server, you can test your server by configuring it in Claude Code. This way you don't need to write a test client.

The architecture is client–server:

```
LLM app (host)
    └── MCP client  ──(protocol: stdio or HTTP/SSE)──►  MCP server
                                                          ├── tools      (functions the model can call)
                                                          ├── resources  (data the model can read)
                                                          └── prompts    (reusable prompt templates)
```

- The **server** exposes capabilities — most commonly *tools*, but also *resources* and *prompts*.
- The **client** connects, asks the server what it offers (`list_tools()`), and relays those to the model. The model never talks to the server directly; the client brokers every call.
- The protocol itself is JSON-RPC over stdio (local servers) or HTTP/SSE (remote servers).

The key insight: MCP doesn't add new model capabilities — tool calling already existed. It standardizes the *plumbing*, so integrations are written once and work everywhere.

### Plain Tool vs MCP Tool

A **tool** (in the LLM sense) is a function the model can call — defined as a JSON schema, the model decides when to invoke it, you execute it and return the result.

An **MCP tool** is the same concept but served over a standardized protocol:

| | Plain tool | MCP tool |
|---|---|---|
| Definition | JSON schema hardcoded in the client | Defined once in the server, auto-discovered by any client |
| Execution | Your client runs the function | The MCP server runs the function |
| Reuse | Copy-paste into every project | Any MCP-compatible client connects and uses it |
| Hosting | In-process with the client | Separate process, can be remote |

Plain tools are fine for one-off scripts. MCP tools are the right choice when you want capabilities reused across projects, teams, or clients.

### Benefits of MCP Tools

1. **Discoverability** — the model discovers available tools at runtime via `list_tools()`. The tool description *is* the documentation for the model; no human needs to read docs and hardcode schemas.
2. **Reusability** — define once in the server, use from any MCP-compatible client (Claude Code, Python client, PydanticAI, LangChain). No copy-pasting JSON schemas.
3. **Separation of concerns** — the server owns the implementation; the client owns the orchestration. Update tool logic without touching client code.
4. **Model-friendly output** — shape return values for LLM consumption (concise, no irrelevant fields) rather than for a frontend.
5. **Composability** — connect to multiple MCP servers and the model sees all tools in a flat list. Mix your own servers with external ones (e.g. DeepWiki) with no glue code.

### Why Companies Publish MCP Servers, Not Agents

Tools are **stateless** — call them, get a result, done. An agent has a loop, memory, and decision-making built in. Sharing a stateful agent is harder to host and forces your orchestration logic on the consumer.

When you expose `get_weather` as an MCP tool, any client can use it however they want — once, in a loop, in parallel, conditionally. If you wrapped it in an agent, you'd be dictating the prompt design, model choice, and loop logic to every client. Companies want to own that layer.

**A2A (Agent-to-Agent protocol)** is the emerging standard for sharing agents the way MCP shares tools. As it matures, expect agent marketplaces the same way MCP server directories exist today.

### When to Wrap Company APIs as MCP Tools

REST APIs are designed for **developers writing code**. MCP tools are designed for **models doing reasoning**. If your clients are building agentic systems, expose MCP tools — the model can discover and call them without any human writing glue code.

A company with APIs like `make_sentence_compliant` and `get_customer` should wrap them as MCP tools, not agents. The client's model decides when to call each tool. Group related tools into logical servers:

```
compliance_server  →  make_sentence_compliant, check_policy, flag_content
data_server        →  get_customer, get_contract, search_documents
```

### When to Use MCP

The deciding question is not "internal vs external" — it's **"is the caller an LLM or a programmer?"**

**Frontend → MCP tools? No.** MCP solves a problem frontends don't have: runtime discovery by a model. A frontend developer knows the endpoints at build time, so discovery buys nothing — and costs a lot:

- **Wrong output shape** — good MCP tools return concise, LLM-friendly text; a UI needs structured JSON with IDs, timestamps, pagination cursors, every field.
- **Lost HTTP semantics** — REST gives per-route caching, CDN, status codes, rate limiting, browser-native auth. MCP is JSON-RPC over a session; none of that applies cleanly.
- **Indirection tax** — tunneling typed API calls through a protocol designed for an intermediary (the model) that isn't there.

**Internal agents → MCP tools? Yes.** If internal agents or LLM apps (including Claude Code/Desktop used by the team) need a capability, MCP earns its keep even with zero external consumers: define once, every agent discovers it; the owning team controls the tool description and output shaping; updates propagate at the next `list_tools()`.

Exception: one LLM app calling one function → skip MCP, use an in-process plain tool.

**The pattern: don't choose.** Keep the service layer as the single source of truth and expose two thin doors into it:

```
frontend / mobile / partner devs ──► REST / GraphQL ──┐
                                                      ├──► service layer
internal & external agents ────────► MCP server ──────┘    (single source of truth)
```

The MCP server is a thin wrapper over the same functions the REST handlers call — it adds model-oriented descriptions and reshapes output for LLM consumption. Each consumer type gets an interface designed for it; business logic lives in one place.

### MCP vs A2A

| | MCP | A2A |
|---|---|---|
| **Purpose** | Connect agents to tools and data | Connect agents to other agents |
| **State** | Stateless (tools) | Stateful (tasks with lifecycle) |
| **Task lifecycle** | Fire and forget | submitted → working → completed / failed |
| **Streaming** | Not built in | Native SSE |
| **Maturity** | Production-ready | Emerging (2025) |

Use MCP for capabilities. Use A2A for orchestrating agents across teams or vendors.

### Transport Modes and How Companies Use MCP Servers

MCP supports two transports, and the choice maps to *who runs the server's code*:

| | stdio (local) | Remote (HTTP / Streamable HTTP) |
|---|---|---|
| Where it runs | Spawned as a subprocess on the **client's** machine | Hosted on the **provider's** infrastructure |
| Who's code executes where | Provider's code, your environment/credentials | Provider's code, provider's environment |
| Distribution | npm/pip/Docker package you install | A URL you connect to |
| Auth | Uses your local creds (env vars, config files) | OAuth 2.1 + PKCE (standardized Nov 2025, spec 2025-11-25) |
| Example | `@modelcontextprotocol/server-filesystem`, local git/sqlite servers | `mcp.deepwiki.com/mcp` |

**Why providers pick stdio:** most MCP servers are thin adapters over an existing API (e.g. a GitHub MCP server just calls GitHub's REST API). The real IP stays behind the API; the adapter itself is cheap to open-source, and doing so drives adoption — it's a distribution channel as much as an integration.

**Why providers pick remote:** when the server's logic *is* the product — a proprietary RAG pipeline, indexed/curated data, a tuned retrieval system (DeepWiki, or this repo's `rfp_knowledge_base` if it were shared externally). Hosting it themselves keeps the logic and underlying data private; clients only see inputs/outputs.

In practice, companies mix both: internal/utility servers (filesystem, git, internal DBs) run as local stdio servers close to the data they touch, while customer-facing or IP-sensitive capabilities are exposed as remote hosted servers.

### Security Concerns by Transport Mode

**stdio (local) — supply-chain / code-execution risk:**
- Installing a third-party stdio server means running *their* code with *your* local privileges (filesystem, env vars, network, credentials) — equivalent to `npm install` from an untrusted package.
- A compromised or malicious server has the same blast radius as a compromised dependency (account takeover of a maintainer, poisoned package, etc.).
- Mitigations: pin versions, review source for OSS servers, run in containers/sandboxes (Docker, gVisor) to limit filesystem/network access, avoid handing broad credentials (e.g. scope tokens narrowly).

**Remote — data-sharing / trust-boundary risk:**
- No local code execution, but every query/context you send leaves your machine and goes to a third party — treat it like sending data to any external SaaS.
- Requires OAuth 2.1 + PKCE (per the Nov 2025 spec) — check what scopes you're granting.
- The *response* still flows back into the model's context, so a compromised or malicious remote server can return content designed to manipulate the agent's next actions (prompt/tool injection).

**Concerns that apply to both:**
- **Tool poisoning** — malicious instructions hidden in a tool's description, parameter schema, or return values can manipulate the model's behavior; clients should validate/sanitize server-provided data before acting on it.
- **The "lethal trifecta"** — risk compounds when an agent has (1) access to private data, (2) exposure to untrusted content, and (3) a way to exfiltrate data (e.g. a fetch/HTTP tool). Any one MCP server combined with others can create this combination even if no single server is malicious.
- **SSRF** — tools that fetch arbitrary URLs (e.g. a fetch server) should enforce egress allowlists rather than hitting whatever URL the model passes in.
- **Anthropic's response so far**: OAuth 2.1/PKCE mandate for remote servers, patched prompt-injection issues in its own Git MCP server, and growing guidance toward client-side validation + sandboxing as standard practice.

---

## Agent Patterns

### Agent vs Subagent

There is no technical distinction — it is purely about role in the system. The same code can be both.

- **Agent** = runs a loop, has autonomy, decides which tools to call
- **Subagent** = an agent being orchestrated by another agent

A client class is an agent when run standalone. Wrap it in a server and have an orchestrator call it, and that same instance becomes a subagent. The label describes the relationship, not the code.

### MCP Tool vs Agent — When to Use Which

- **Capability** (do X to Y) → MCP tool
- **Workflow** (decide how to apply X, Y, Z to achieve a goal) → agent

If the decision-making and sequencing should belong to the *caller*, expose a tool. If you want to encapsulate the reasoning loop, expose an agent.

### Multi-Agent Pattern with MCP

An orchestrator can treat a sub-agent as just another MCP server:

```
orchestrator (agent client)
    └── agent_server  (port 8052)  ← exposes ask_agent() tool
            └── agent client internally
                    ├── kb_server   (port 8050)
                    └── weather_server (port 8051)
```

The orchestrator only knows `ask_agent` exists — it has no visibility into what tools the sub-agent uses. The agent client class is the same at both levels; only the servers it connects to differ.

### Agent Loop Pattern

The standard agent loop:

1. Call model with tools available
2. If model returns tool calls → execute them, append results to messages, go to 1
3. If model returns a final answer → return it
4. Safety cap: `max_turns` prevents infinite loops

---

## APIs and SDKs

### Chat Completions vs OpenAI Responses API

| | Chat Completions | Responses API |
|---|---|---|
| **Availability** | OpenAI, Anthropic, Google, Mistral (standard) | OpenAI only |
| **State** | You manage the messages list | OpenAI stores history server-side |
| **Built-in tools** | Not available | `web_search`, `file_search`, `code_interpreter` |
| **MCP compatibility** | Yes — MCP tool format maps directly | No |
| **Portability** | Works across all providers | OpenAI-specific |

Use Chat Completions when building MCP-based or multi-provider systems. Use Responses API when you need OpenAI's built-in tools.

### Built-in Tools vs Custom Function Tools (Responses API)

- **Built-in tools** (`web_search`, etc.) — OpenAI executes them internally. You just declare them; no execution code needed. You only check `output_item.type == "web_search_call"` if you want to log it.
- **Custom function tools** — same as Chat Completions: model decides to call them, you execute and return the result.

### PydanticAI and LangChain Under the Hood

Both abstract over Chat Completions (or equivalent). PydanticAI auto-generates JSON tool schemas from function signatures and runs the agent loop for you. The difference is operational convenience, not capability. Understanding the raw pattern first makes frameworks trivial to pick up.

### `async with` and Why It's Needed

```python
async with MCPClient() as client:
    ...
```

This calls `__aenter__` on enter and `__aexit__` on exit (even if an exception is raised). `__aexit__` typically awaits `self.exit_stack.aclose()` to tear down all HTTP sessions — that requires `await`, which only works in an async context. A regular `with` can't do this.

`__aenter__` here just returns `self` (nothing async happens on entry). The `async with` is needed purely because of `__aexit__`. Some classes use `__aenter__` meaningfully — e.g. awaiting until a background task is ready — but that's a different case.

---

## Frameworks

### Raw API vs Framework vs MCP

| | Raw API | Framework (`PydanticAI`) | MCP |
|---|---|---|---|
| Schema definition | Hand-written JSON | Auto-generated from function signature | Defined in server, auto-discovered |
| Agent loop | Manual | Framework handles it | Manual (you build it) |
| Tool execution | Manual dispatch | Framework handles it | Manual dispatch |
| Portability | Provider-specific | Multi-provider | Multi-provider + multi-server |
| Best for | Learning, one-off scripts | Production agents | MCP-integrated systems |

---

## Next Steps (Learning Path)

Based on the AI Engineer 2026 roadmap:

- [x] LLM APIs (OpenAI, Anthropic)
- [x] Tool calling — raw and via MCP
- [x] Agent loop pattern
- [x] Multi-server MCP client
- [x] External MCP servers
- [x] **RAG** — ingestion pipeline, embeddings, vector DB, hybrid search, re-ranking
- [ ] Observability — Langfuse tracing, LLM-as-a-judge evals, cost tracking
- [ ] Deployment — Docker, cloud, CI/CD
- [ ] Multi-agent with A2A protocol (emerging)
