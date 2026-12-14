# AI Thực Chiến: Applied AI Engineering Labs

My lab work from **AI Thực Chiến** ("AI in Action"), a hands-on program run by VinUniversity for engineers who build real AI products. I took it in April and May 2026.

The program follows the life cycle of an LLM application: calling a model API, building agents and RAG pipelines, adding guardrails and evaluation, fine-tuning and aligning models, then deploying and operating them. Each folder below is one lab with its own README, and each lab keeps its original commit history.

## Labs

| Lab | Topic | What the lab covers |
|:---:|---|---|
| 01 | [LLM API foundation](lab01-llm-api-foundation/) | OpenAI Chat Completions calls, sampling parameters, GPT-4o against GPT-4o-mini, a streaming chatbot with conversation history |
| 04 | [First agent with tools](lab04-travelbuddy-agent/) | TravelBuddy, a LangGraph travel-planning agent with live flight lookup, session memory and prompt-injection defences |
| 05 | [AI product thinking](lab05-ai-product-thinking/) | Product analysis of the Vietnam Airlines NEO chatbot: current and target flow, user paths, data flywheel |
| 07 | [Embeddings and vector store](lab07-embedding-vector-store/) | Chunking strategies, a vector store with search, filter and delete, RAG on Vietnamese legal text, an embedder comparison, an advanced RAG pipeline for Vietnamese administrative procedures |
| 10 | [Data cleaning](lab10-data-cleaning/) | Sanitising raw records: personal data, duplicates, outliers |
| 11 | [Guardrails and human in the loop](lab11-guardrails-hitl/) | Defence-in-depth pipeline: injection detection, topic filter, output filter with an LLM judge, NeMo Guardrails, confidence-based escalation, red teaming |
| 12 | [Cloud deployment](lab12-cloud-deployment/) | From localhost to production: Docker, cloud deployment, API gateway, scaling and reliability |
| 14 | [Evaluation factory](lab14-evaluation-factory/) | Automated benchmark for an agent: golden dataset, retrieval and LLM-judge evaluation, async runner, failure analysis |
| 16 | [Reflexion agent](lab16-reflexion-agent/) | Reflexion agent on a local LLM runtime (Ollama), benchmarked on HotpotQA |
| 17 | [Memory systems for agents](lab17-multi-memory-agent/) | LangGraph agent with short-term (Redis), long-term (ChromaDB), episodic and semantic memory, plus a token budget manager |
| 18 | [Production RAG](lab18-production-rag/) | Chunking, search, reranking and evaluation modules, PDF and OCR ingestion, a Qdrant index, comparison with a naive baseline |
| 19 | [GraphRAG](lab19-graphrag/) | GraphRAG compared with flat RAG on a tech-company corpus and a Wikipedia experiment, with token and cost analysis |
| 20 | [Multi-agent research system](lab20-multi-agent-research/) | Supervisor, researcher, analyst and writer agents, benchmarked against a single-agent baseline |
| 21 | [LoRA and QLoRA fine-tuning](lab21-lora-finetuning/) | Fine-tuning on a free Colab T4 with a rank experiment (r = 8, 16, 64), loss curves and a qualitative comparison |
| 22 | [DPO and ORPO alignment](lab22-dpo-alignment/) | From supervised fine-tuning to preference learning: DPO adapter, SFT against SFT+DPO, merge, GGUF export, serving |
| 23 | [LangGraph orchestration](lab23-langgraph-orchestration/) | Support-ticket agent as an 11-node StateGraph: conditional routing, retries, human approval, persistence, metrics |
| 24 | [Evaluation and guardrail system](lab24-eval-guardrails/) | RAGAS evaluation, failure clustering, LLM judge with human calibration, input, topic and output guardrails, latency benchmark, CI gate |
| 25 | [Reliability engineering](lab25-reliability-engineering/) | Reliability layer for an LLM gateway: circuit breaker, fallback chain, exact and semantic cache on Redis, availability and latency metrics |
| 26 | [MCP server](lab26-mcp-sqlite-server/) | FastMCP server over SQLite with search, insert and aggregate tools, schema resources, bearer-token auth and a PostgreSQL adapter |
| 27 | [Human-in-the-loop PR review agent](lab27-hitl-pr-review-agent/) | LangGraph agent that reviews pull requests, approves or escalates by confidence, and writes a SQLite audit trail |

Lab numbers follow the course days. This repository holds the labs I submitted as individual repositories.

## Team project

In the build phase of the program, our team of three built **VinLearn**, an AI adaptive learning platform: [AI-IN-ACTION---AI-Adaptive-Learning-Platform](https://github.com/luannnguyenai/AI-IN-ACTION---AI-Adaptive-Learning-Platform). My part was the frontend and UI/UX, the placement assessment (IRT and computerised adaptive testing), the knowledge graph and the recommendation engine.

## Notes

- Starter code, lab instructions and rubrics were written by the course staff. Their commits are kept in the history next to mine.
- The r = 64 adapter weights of Lab 21 (59 MB) are a [release asset](https://github.com/luannnguyenai/AI-Thuc-Chien/releases/tag/lab21-adapters), not part of the git tree.
- The labs were first published as one repository per lab and were merged into this repository in December 2026.
