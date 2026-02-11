from langgraph.graph import StateGraph, END
from typing import TypedDict, Literal
from groq import Groq
import os

GROQ_API_KEY = os.getenv("#")
client = Groq(api_key=GROQ_API_KEY)
GROQ_MODEL = "llama-3.1-8b-instant"


class CallAgentState(TypedDict):
    transcript: str
    sentiment: str
    quality_score: int
    review_reason: str
    analysis: str
    supervisor_message: str
    customer_message: str
    decision: str
    activated_agents: list[str]


def groq_generate(prompt: str, max_tokens: int = 512) -> str:
    resp = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=max_tokens,
        temperature=0.2,
    )
    return resp.choices[0].message.content or ""


def triage_agent(state: CallAgentState):
    prompt = f"""
You are a QA triage agent.

Transcript: {state['transcript'][:500]}...
Sentiment: {state['sentiment']}
Score: {state['quality_score']}/100
Flags: {state['review_reason']}

If score < 40 → answer "escalate".
If 40 ≤ score < 70 or sentiment NEGATIVE → answer "needs_review".
Else → answer "ok".

Reply with exactly one word: escalate, needs_review, or ok.
"""
    decision = groq_generate(prompt, max_tokens=10).strip().lower()


    return {
        "decision": decision,
        "activated_agents": ["triage_agent"],
    }


def should_activate_analysis(state: CallAgentState) -> Literal["analysis_agent", "summary_writer"]:
    if state.get("decision") in ("needs_review", "escalate"):
        return "analysis_agent"
    return "summary_writer"


def should_activate_writer(state: CallAgentState) -> Literal["writer_agent", "escalation_writer"]:
    if state.get("decision") == "escalate":
        return "escalation_writer"
    return "writer_agent"


def analysis_agent(state: CallAgentState):
    prompt = f"""
You are a senior QA analyst.

Transcript:
{state['transcript']}

Sentiment: {state['sentiment']}, Score: {state['quality_score']}/100, Flags: {state['review_reason']}

1. Brief justification of score and sentiment.
2. 3 bullet points with issues or good behaviors.
3. Risk level: LOW, MEDIUM, or HIGH.

Keep it concise and actionable.
"""
    analysis = groq_generate(prompt, max_tokens=300)
    return {
        "analysis": analysis,
        "activated_agents": state.get("activated_agents", []) + ["analysis_agent"],
    }


def writer_agent(state: CallAgentState):
    prompt = f"""
You are writing outputs for a call center QA dashboard.

Transcript:
{state['transcript']}

Analysis:
{state['analysis']}

Return in this format:

Supervisor:
[3–5 lines, internal QA summary]

Customer:
[Plain text email, 3–5 lines, polite, no placeholders like [Your Company Name]]
"""
    text = groq_generate(prompt, max_tokens=500)
    sup, cust = parse_writer_output(text)
    return {
        "supervisor_message": sup,
        "customer_message": cust,
        "activated_agents": state.get("activated_agents", []) + ["writer_agent"],
    }


def escalation_writer(state: CallAgentState):
    prompt = f"""
You are writing urgent QA outputs for a CRITICAL call.

Transcript:
{state['transcript']}

Analysis:
{state['analysis']}

Supervisor:
Write a 3–5 line escalation summary starting with "🚨 ESCALATION REQUIRED".

Customer:
Write a clear apology email (3–5 lines, plain text).
"""
    text = groq_generate(prompt, max_tokens=500)
    sup, cust = parse_writer_output(text)
    return {
        "supervisor_message": sup,
        "customer_message": cust,
        "activated_agents": state.get("activated_agents", []) + ["escalation_writer"],
    }


def summary_writer(state: CallAgentState):
    prompt = f"""
You are writing a quick summary for a good call.

Transcript (snippet):
{state['transcript'][:300]}

Sentiment: {state['sentiment']}, Score: {state['quality_score']}/100

Supervisor:
2–3 lines explaining why the call was good.

Customer:
Short thank-you message (2–4 lines, plain text).
"""
    text = groq_generate(prompt, max_tokens=300)
    sup, cust = parse_writer_output(text)
    return {
        "supervisor_message": sup,
        "customer_message": cust,
        "activated_agents": state.get("activated_agents", []) + ["summary_writer"],
    }


def parse_writer_output(text: str) -> tuple[str, str]:
    lower = text.lower()
    if "supervisor:" in lower and "customer:" in lower:
        parts = text.split("Customer:", 1)
        sup = parts[0].replace("Supervisor:", "").strip()
        cust = parts[1].strip()
        return sup, cust
    lines = [l for l in text.splitlines() if l.strip()]
    mid = len(lines) // 2
    return "\n".join(lines[:mid]), "\n".join(lines[mid:])


# Build graph
graph = StateGraph(CallAgentState)
graph.add_node("triage_agent", triage_agent)
graph.add_node("analysis_agent", analysis_agent)
graph.add_node("writer_agent", writer_agent)
graph.add_node("escalation_writer", escalation_writer)
graph.add_node("summary_writer", summary_writer)

graph.set_entry_point("triage_agent")

graph.add_conditional_edges(
    "triage_agent",
    should_activate_analysis,
    {
        "analysis_agent": "analysis_agent",
        "summary_writer": "summary_writer",
    },
)

graph.add_conditional_edges(
    "analysis_agent",
    should_activate_writer,
    {
        "writer_agent": "writer_agent",
        "escalation_writer": "escalation_writer",
    },
)

graph.add_edge("writer_agent", END)
graph.add_edge("escalation_writer", END)
graph.add_edge("summary_writer", END)

call_agent_app = graph.compile()
