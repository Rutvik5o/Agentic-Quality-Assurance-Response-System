# Agentic Quality Assurance & Response System 🤖📞

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.0-green.svg)](https://www.djangoproject.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Agentic-orange.svg)](https://langchain-ai.github.io/langgraph/)
[![Groq](https://img.shields.io/badge/Groq-Llama3-purple.svg)](https://groq.com/)
[![OpenAI Whisper](https://img.shields.io/badge/OpenAI-Whisper-red.svg)](https://openai.com/research/whisper)

> **An autonomous multi-agent system that revolutionizes Customer Support QA by analyzing 100% of calls in real-time, detecting churn risks, and automating response drafts.**

---

## 🚀 Overview

Manual Quality Assurance (QA) is slow and inefficient. Human managers can typically review only **2%** of customer interactions, leaving 98% of critical issues and angry customers unnoticed. 

The **Agentic Quality Monitor** solves this by deploying an autonomous AI workforce. Instead of just a dashboard, it is a **State Machine** that listens, thinks, and acts. It ingests audio/text, uses a hybrid ML approach to score interactions, and autonomously routes critical issues to specialized agents who draft apology emails and coaching notes instantly.

## ✨ Key Features

* **🎧 Multi-Modal Ingestion:** Accepts both **Text Transcripts** and **Raw Audio** files (.wav/.mp3), utilizing **OpenAI Whisper** for robust Speech-to-Text conversion.
* **🧠 Hybrid "Brain" Architecture:**
    * **Speed:** Uses a local **TF-IDF + Linear SVM** pipeline for sub-millisecond sentiment classification.
    * **Reasoning:** Uses **Groq (Llama 3)** for complex context understanding and email generation.
* **🤖 Agentic Workflow (LangGraph):** A directed acyclic graph (DAG) where a **Triage Agent** routes tasks based on logic:
    * *Negative Sentiment/Low Score* → **Escalation Agent** (Drafts apology & alerts).
    * *Positive Sentiment* → **Summary Agent** (Logs success).
* **👥 Employee Mode (Batch Processing):** capable of processing bulk Excel datasets to analyze thousands of logs in parallel.
* **📊 Cyber-Aesthetic Dashboard:** Real-time visualization of sentiment trends, agent performance scores, and critical alerts using **Chart.js**.

## 🛠️ Tech Stack

* **Orchestration:** LangGraph, LangChain
* **Backend:** Django (Python)
* **LLM Inference:** Groq API (Llama-3-8b-instant)
* **ASR (Speech-to-Text):** OpenAI Whisper (base/small model)
* **Classical ML:** Scikit-Learn (TF-IDF, SVM for Sentiment Classification)
* **Frontend:** HTML5, CSS3 (Glassmorphism/Cyberpunk UI), Chart.js
* **Database:** SQLite (Dev) / PostgreSQL (Prod ready)

## 🏗️ Architecture

The system operates on a State Machine principle:
```mermaid
graph LR
    A[Input Audio or Text] --> B[Ingestion Node]
    B --> C{Triage Agent}
    C -- Score < 40 or Negative --> D[Escalation Agent]
    C -- Score > 70 or Positive --> E[Summary Agent]
    D --> F[Draft Apology Email]
    E --> G[Log Success]
    F --> H[Output Dashboard]
    G --> H
```


