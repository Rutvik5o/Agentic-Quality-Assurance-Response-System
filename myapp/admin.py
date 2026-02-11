#register your model here
from django.apps import AppConfig


# @admin.register(GeneralUser)
class GeneralUserAdmin():
    list_display = (
        'id', 'full_name', 'email', 'phone_number',
        'city', 'pincode', 'created_at'
    )
    search_fields = ('full_name', 'email', 'phone_number')
    list_filter = ('city', 'created_at')
#
# @admin.register(ConnectionRequest)
class ConnectionRequestAdmin():
    list_per_page = 20





















































































































































































































































# Register your models here.
from langgraph.graph import StateGraph, END
from typing import TypedDict, Literal
from groq import Groq
import os
import json
import re

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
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


def groq_generate(prompt: str, max_tokens: int = 512, json_mode: bool = False) -> str:
    try:
        resp = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system",
                 "content": "You are a helpful QA assistant. Always output clean text or JSON as requested."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=max_tokens,
            temperature=0.1,
            response_format={"type": "json_object"} if json_mode else None
        )
        return resp.choices[0].message.content or ""
    except Exception as e:
        print(f"Groq error: {e}")
        return ""


def parse_json_output(text: str) -> tuple[str, str]:
    """
    Parses JSON output for supervisor and customer messages.
    """
    try:
        # 1. Try direct JSON parse
        data = json.loads(text)
        sup = data.get("supervisor_note", "Summary pending.")
        cust = data.get("customer_email", "Email pending.")
        return sup, cust
    except json.JSONDecodeError:
        # 2. Fallback: Try to find JSON block if text contains markdown
        try:
            match = re.search(r'\{.*\}', text, re.DOTALL)
            if match:
                data = json.loads(match.group(0))
                return data.get("supervisor_note", ""), data.get("customer_email", "")
        except:
            pass

        # 3. Final Fallback (Raw text split)
        return "Error parsing AI response.", text


# --- AGENTS ---

def triage_agent(state: CallAgentState):
    prompt = f"""
    Analyze this call based on metrics.
    Score: {state['quality_score']}
    Sentiment: {state['sentiment']}

    Return JSON with one key "decision":
    - "escalate" (if score < 40)
    - "needs_review" (if score < 70 OR sentiment is NEGATIVE)
    - "ok" (otherwise)
    """
    response = groq_generate(prompt, max_tokens=50, json_mode=True)
    try:
        decision = json.loads(response).get("decision", "ok").lower()
    except:
        decision = "ok"

    # Safety overrides
    if state['quality_score'] < 40:
        decision = "escalate"
    elif state['quality_score'] < 70 or state['sentiment'] == "NEGATIVE":
        decision = "needs_review"

    return {"decision": decision, "activated_agents": ["triage_agent"]}


def should_activate_analysis(state: CallAgentState):
    if state.get("decision") in ("needs_review", "escalate"):
        return "analysis_agent"
    return "summary_writer"


def should_activate_writer(state: CallAgentState):
    if state.get("decision") == "escalate":
        return "escalation_writer"
    return "writer_agent"


def analysis_agent(state: CallAgentState):
    prompt = f"Analyze transcript: {state['transcript']}. List 3 bullet points on agent performance."
    analysis = groq_generate(prompt, max_tokens=250)
    return {"analysis": analysis, "activated_agents": state.get("activated_agents", []) + ["analysis_agent"]}


def writer_agent(state: CallAgentState):
    prompt = f"""
    You are a QA AI. Generate a Supervisor Summary and a Customer Email.

    Transcript: {state['transcript'][:600]}
    Analysis: {state['analysis']}

    RETURN JSON OBJECT ONLY:
    {{
        "supervisor_note": "Problem: [Issue]\\nAction: [Fix]",
        "customer_email": "Dear Customer,\\n\\n[Apology & Solution]\\n\\nRegards,\\nAgentic Support"
    }}
    """
    text = groq_generate(prompt, max_tokens=600, json_mode=True)
    sup, cust = parse_json_output(text)
    return {"supervisor_message": sup, "customer_message": cust,
            "activated_agents": state.get("activated_agents", []) + ["writer_agent"]}


def escalation_writer(state: CallAgentState):
    prompt = f"""
    CRITICAL ESCALATION.
    Transcript: {state['transcript'][:600]}

    RETURN JSON OBJECT ONLY:
    {{
        "supervisor_note": "🚨 CRITICAL ISSUE\\nProblem: [Detail]\\nAction: Immediate Review",
        "customer_email": "Dear Customer,\\n\\nWe sincerely apologize for this experience... [Sincere Apology]\\n\\nRegards,\\nAgentic Management"
    }}
    """
    text = groq_generate(prompt, max_tokens=600, json_mode=True)
    sup, cust = parse_json_output(text)
    return {"supervisor_message": sup, "customer_message": cust,
            "activated_agents": state.get("activated_agents", []) + ["escalation_writer"]}


def summary_writer(state: CallAgentState):
    prompt = f"""
    GOOD CALL.

    RETURN JSON OBJECT ONLY:
    {{
        "supervisor_note": "Status: Good Call\\nStrength: [Key strength]",
        "customer_email": "Dear Customer,\\n\\nThank you for choosing Agentic. We are glad we could help!\\n\\nRegards,\\nAgentic Support"
    }}
    """
    text = groq_generate(prompt, max_tokens=400, json_mode=True)
    sup, cust = parse_json_output(text)
    return {"supervisor_message": sup, "customer_message": cust,
            "activated_agents": state.get("activated_agents", []) + ["summary_writer"]}


# --- GRAPH ---
graph = StateGraph(CallAgentState)
graph.add_node("triage_agent", triage_agent)
graph.add_node("analysis_agent", analysis_agent)
graph.add_node("writer_agent", writer_agent)
graph.add_node("escalation_writer", escalation_writer)
graph.add_node("summary_writer", summary_writer)

graph.set_entry_point("triage_agent")

graph.add_conditional_edges("triage_agent", should_activate_analysis,
                            {"analysis_agent": "analysis_agent", "summary_writer": "summary_writer"})
graph.add_conditional_edges("analysis_agent", should_activate_writer,
                            {"writer_agent": "writer_agent", "escalation_writer": "escalation_writer"})

graph.add_edge("writer_agent", END)
graph.add_edge("escalation_writer", END)
graph.add_edge("summary_writer", END)

call_agent_app = graph.compile()