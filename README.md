# Selfology Bot — AI Psychology Coach

An AI-powered psychology coaching Telegram bot that builds a persistent digital personality model of each user through structured psychological programs and provides personalized coaching conversations.

**Live bot**: [@SelfologyMeCoachBot](https://t.me/SelfologyMeCoachBot)

## What It Does

1. **Structured Self-Discovery** — 29 psychology programs with 657 questions across 190 thematic clusters. Users answer questions; AI analyzes responses in real-time to build a multi-dimensional personality profile.

2. **AI Coaching Chat** — Personalized conversations informed by the user's personality model. The coach adapts communication style, question depth, and intervention techniques based on Big Five traits and conversation history.

3. **Persistent Digital Personality** — Each interaction updates a vector-based personality model stored in Qdrant. The system tracks personality evolution over time, detecting breakthroughs and patterns.

## Architecture

```
                    Telegram User
                         |
                    aiogram FSM (Redis)
                         |
              SelfologyController (Mixins)
                /        |        \
    Onboarding      AI Coach      Profile
    Orchestrator    Service       Service
        |              |              |
   ClusterRouter   6 Components   UserDAO
   AnalysisPipeline    |
   FatigueDetector     |
        |              |
   +---------+---------+---------+
   |         |         |         |
PostgreSQL  Qdrant   OpenAI   Anthropic
(profiles)  (vectors) (embed)  (analysis)
```

### AI Coach Components

| Component | Purpose |
|-----------|---------|
| **Enhanced AI Router** | Routes to Claude/GPT-4/GPT-4o-mini based on psychological context |
| **Adaptive Communication** | Adjusts depth, tone, structure based on Big Five traits |
| **Deep Question Generator** | 5 categories: contradictions, patterns, resistance, desires, deepening |
| **Micro Interventions** | Reframing, anchoring, gentle challenge techniques |
| **Confidence Calculator** | 5-factor scoring for honest uncertainty communication |
| **Vector Storytelling** | 132-point personality narrative with breakthrough detection |

### Smart AI Routing

Cost optimization through intelligent model selection:

```
GPT-4o-mini (80%) — simple interactions       ~$0.15/1M tokens
GPT-4o      (15%) — emotional support         ~$2.50/1M tokens
Claude       (5%) — crisis, deep psychology   ~$3.00/1M tokens
```

Result: ~$0.25/user/month vs $1.50+ with single premium model.

## Tech Stack

- **Bot Framework**: aiogram 3.x + Redis FSM (persistent states)
- **Database**: PostgreSQL (user profiles, answers, analysis)
- **Vector DB**: Qdrant (personality embeddings, semantic search)
- **AI Models**: OpenAI GPT-4o/mini + Anthropic Claude Sonnet
- **Embeddings**: OpenAI text-embedding-3-small (1536D)
- **Infrastructure**: Docker, Redis (FSM + cache + instance locking)

## Key Design Decisions

**RAG for Personality Context** — LLMs don't have persistent memory. On each conversation, the system retrieves the user's personality vector from Qdrant + recent analysis from PostgreSQL and builds a ~5K token "dossier" in the system prompt. The LLM operates as if it deeply knows the user.

**Cluster-Based Onboarding** — Instead of a linear questionnaire, questions are organized into thematic clusters within programs. Three modes: AI auto-selection (builds profile fastest), manual program choice, or resume unfinished clusters.

**Energy Safety** — Questions have energy dynamics (OPENING, NEUTRAL, PROCESSING, HEAVY, HEALING). The system never sequences HEAVY->HEAVY questions and always balances with HEALING. A fatigue detector monitors user engagement patterns.

**Single Instance Locking** — Redis SET NX prevents duplicate bot instances (common issue with Telegram long polling).

## Project Structure

```
selfology_bot/
  bot/handlers/        — Telegram handler mixins (onboarding, program, chat)
  services/onboarding/ — Orchestrator, ClusterRouter, AnalysisPipeline, FatigueDetector
  ai/                  — AI clients and routing logic
  analysis/            — Answer analyzer, trait extractor, embedding creator
  database/            — DAO layer (UserDAO, OnboardingDAO, AnalysisDAO)
  messages/            — Template system with human-readable names
  monitoring/          — Auto-retry, pipeline checks, metrics

services/
  chat_coach.py        — ChatCoachService (6 AI coaching components)
  message_analyzer.py  — Message intent/emotion analysis

coach/components/      — Individual coaching components
intelligent_question_core/ — 657 questions database with metadata

selfology_controller.py — Main entry point
```

## Running Locally

```bash
# Prerequisites: PostgreSQL, Redis, Qdrant running

# Setup
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Configure
cp .env.example .env  # Add: BOT_TOKEN, DB_PASSWORD, OPENAI_API_KEY, ANTHROPIC_API_KEY

# Initialize database
python scripts/setup_database.py

# Run with hot reload
./run-local.sh
```

## License

Private project. All rights reserved.

---

Built by [@ksnk](https://ksnk.me) | Part of the [Selfology](https://selfology.me) framework
