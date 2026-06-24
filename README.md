# NL-to-App Compiler

A compiler-inspired AI system that converts natural language product requirements into structured application schemas through a multi-stage generation pipeline.

## Overview

This project demonstrates how Large Language Models can be orchestrated like a compiler to transform a user prompt into a validated software blueprint.

Instead of generating an entire application in a single prompt, the system follows a structured pipeline:

Natural Language Prompt → Intent Extraction → System Design → Schema Generation → Validation & Refinement → Final App Schema

## Architecture

### Stage 1: Intent Extraction

Extracts structured product requirements from natural language.

Outputs:

* Application Name
* Application Type
* Features
* User Roles
* Entities
* Assumptions
* Clarifications

### Stage 2: System Design

Converts intent into a high-level software architecture.

Outputs:

* Pages
* User Flows
* Core Modules
* Relationships

### Stage 3: Schema Generation

Generates four independent schemas:

#### UI Schema

Defines pages, routes, and UI components.

#### API Schema

Defines endpoints, methods, parameters, and permissions.

#### Database Schema

Defines tables, columns, relationships, and keys.

#### Auth Schema

Defines roles, permissions, and authentication strategy.

### Stage 4: Validation & Refinement

Performs:

* Cross-layer validation
* Consistency checks
* Schema repair
* Error detection

Outputs a validated application schema.

---

## Project Structure

```text
project/
│
├── server.py
├── llm_client.py
│
├── models/
│   ├── intent_model.py
│   ├── design_model.py
│   └── schema_model.py
│
├── pipeline/
│   ├── intent.py
│   ├── design.py
│   ├── schema.py
│   ├── refine.py
│   ├── validator.py
│   └── orchestrator.py
│
├── eval/
│   ├── dataset.py
│   └── run_eval.py
│
└── README.md
```

---

## Tech Stack

* Python
* FastAPI
* Pydantic
* Anthropic / Mistral (LLM Layer)
* Uvicorn

---

## Installation

Clone the repository:

```bash
git clone <repository-url>
cd nl-to-app-compiler
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file:

```env
ANTHROPIC_API_KEY=your_api_key
```

Run the server:

```bash
uvicorn server:app --reload
```

---

## API Endpoints

### Health Check

```http
GET /health
```

Response:

```json
{
  "status": "ok"
}
```

### Compile Application

```http
POST /compile
```

Request:

```json
{
  "prompt": "Build a CRM system for sales teams"
}
```

Response:

```json
{
  "success": true,
  "app_name": "CRM System",
  "schema": {
    "...": "..."
  }
}
```

---

## Sample Prompt

```text
Build a CRM system for sales teams
```

### Generated Features

* Dashboard
* Lead Management
* Customer Management
* Reports
* Role-Based Access Control

---

## Evaluation

Example evaluation dataset:

```python
DATASET = [
    "Build a CRM system",
    "Create an E-commerce platform",
    "Build a Hospital Management System",
    "Create a Learning Management System",
    "Build an HR Management Portal"
]
```

Run evaluation:

```bash
python eval/run_eval.py
```

Metrics:

* Success Rate
* Validation Errors
* Retry Counts
* Latency Per Stage

---

## Key Features

* Multi-stage compiler architecture
* Structured intermediate representations
* Independent schema generation
* Cross-layer validation
* Automated schema refinement
* FastAPI integration
* Extensible pipeline design

---

## Future Improvements

* Direct code generation
* React frontend generation
* SQL schema export
* OpenAPI specification generation
* Multi-model support
* Agentic refinement loops

---

## Author

Shailja Gupta

AI/ML Engineering Project
NL-to-App Compiler System
