# from langgraph.graph import StateGraph, END
# from langchain_core.tools import tool
# from langchain.agents import create_react_agent, AgentExecutor
# from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
# from langchain_core.messages import HumanMessage
# from typing import TypedDict, Literal, List
# from groq import Groq
# import os
# import json
# from django.conf import settings
#
# GROQ_API_KEY = getattr(settings, 'GROQ_API_KEY', os.getenv("#"))
# MODEL = "llama-3.1-8b-instant"
#
# client = Groq(api_key=GROQ_API_KEY)
#
#
# @tool
# def analyze_sentiment(transcript: str) -> str:
#     """Analyze call sentiment and return: POSITIVE | NEGATIVE | NEUTRAL"""
#     prompt = f"""Analyze this call transcript sentiment:
# {transcript[:1000]}
#
# Return ONLY: POSITIVE | NEGATIVE | NEUTRAL"""
#     response = client.chat.completions.create(
#         model=MODEL,
#         messages=[{"role": "user", "content": prompt}],
#         temperature=0.1
#     )
#     return response.choices[0].message.content.strip().upper()
#
#
# @tool
# def calculate_risk_score(quality_score: int, sentiment: str, flags: str) -> str:
#    """tool"""
#     prompt = f"""Calculate risk level for call:
#     Quality Score: {quality_score}
#     Sentiment: {sentiment}
#     Flags: {flags}
#
#     Return ONLY: LOW | MEDIUM | HIGH"""
#     response = client.chat.completions.create(
#         model=MODEL,
#         messages=[{"role": "user", "content": prompt}],
#         temperature=0.0
#     )
#     return response.choices[0].message.content.strip().upper()
#
#
# @tool
# def extract_key_issues(transcript: str) -> str:
#     """Extract 3 key issues from transcript as bullet points"""
#     prompt = f"""Extract 3 KEY ISSUES from this transcript:
# {transcript[:1500]}
#
# Return ONLY 3 bullet points:"""
#     response = client.chat.completions.create(
#         model=MODEL,
#         messages=[{"role": "user", "content": prompt}],
#         temperature=0.3
#     )
#     return response.choices[0].message.content.strip()
#
#
# @tool
# def generate_supervisor_summary(analysis: str, risk: str) -> str:
#     """Generate 3-5 line internal supervisor summary"""
#     prompt = f"""Write 3-5 line SUPERVISOR SUMMARY based on:
# Analysis: {analysis}
# Risk Level: {risk}
#
# Format: Professional internal note"""
#     response = client.chat.completions.create(
#         model=MODEL,
#         messages=[{"role": "user", "content": prompt}],
#         temperature=0.2
#     )
#     return response.choices[0].message.content.strip()
#
#
# @tool
# def generate_customer_email(severity: str, issues: str) -> str:
#     """Generate polite customer email based on severity"""
#     templates = {
#         "LOW": "Thank-you message (2-4 lines)",
#         "MEDIUM": "Polite review summary (3-5 lines)",
#         "HIGH": "Apology + resolution (3-5 lines)"
#     }
#     prompt = f"""Write {templates.get(severity, 'polite')} customer email about:
# Issues: {issues[:500]}
#
# Tone: Professional, empathetic, actionable"""
#     response = client.chat.completions.create(
#         model=MODEL,
#         messages=[{"role": "user", "content": prompt}],
#         temperature=0.4
#     )
#     return response.choices[0].message.content.strip()
#
#
#
# class CallAgentState(TypedDict):
#     transcript: str
#     sentiment: str
#     quality_score: int
#     review_reason: str
#     phase: str
#     decision: str
#     analysis: str
#     risk_level: str
#     supervisor_message: str
#     customer_message: str
#     activated_agents: List[str]
#     retries: int
#
#
#
# def create_qa_agent(system_prompt: str, tools: List = None) -> AgentExecutor:
#     """Create ReAct agent with tools."""
#     if tools is None:
#         tools = []
#
#     prompt = ChatPromptTemplate.from_messages([
#         ("system", system_prompt),
#         MessagesPlaceholder(variable_name="chat_history"),
#         ("user", "{input}"),
#         MessagesPlaceholder(variable_name="agent_scratchpad"),
#     ])
#
#     agent = create_react_agent(client, tools, prompt)
#     return AgentExecutor(agent=agent, tools=tools, verbose=True, max_iterations=3)
#
#
# # Individual specialized agents
# TRIAGE_AGENT = create_qa_agent("""
# You are QA TRIAGE_AGENT. Use tools to analyze call quality.
#
# Available tools:
# - analyze_sentiment: Get POSITIVE/NEGATIVE/NEUTRAL
# - calculate_risk_score: Get LOW/MEDIUM/HIGH risk
#
# Rules:
# - score < 40 OR "NEGATIVE" → "escalate"
# - score 40-69 OR "NEGATIVE" → "needs_review"
# - else → "ok"
#
# Final Answer format: {"decision": "escalate|needs_review|ok"}
# """, [analyze_sentiment, calculate_risk_score])
#
# ANALYSIS_AGENT = create_qa_agent("""
# You are senior QA ANALYSIS_AGENT. Use tools for deep analysis.
#
# Available tools:
# - extract_key_issues: Get 3 bullet points
# - calculate_risk_score: Risk assessment
#
# Return comprehensive analysis:
# 1. 1-2 sentence justification
# 2. 3 bullet points (use tool)
# 3. Risk level (use tool)
# 4. Action recommendation
# """, [extract_key_issues, calculate_risk_score])
#
# WRITER_AGENT = create_qa_agent("""
# You are WRITER_AGENT for standard reviews.
#
# Available tools:
# - generate_supervisor_summary: Internal note
# - generate_customer_email: Customer comms
#
# Generate both messages. Final Answer:
# {"supervisor": "...", "customer": "..."}
# """, [generate_supervisor_summary, generate_customer_email])
#
# ESCALATION_AGENT = create_qa_agent("""
# CRITICAL ESCALATION_AGENT. High risk calls only.
#
# Use tools to create urgent messages.
# Final Answer: {"supervisor": "🚨 ESCALATION...", "customer": "Apology..."}
# """, [generate_supervisor_summary, generate_customer_email])
#
# SUMMARY_AGENT = create_qa_agent("""
# Good call SUMMARY_AGENT.
#
# Generate positive acknowledgment messages using tools.
# """, [generate_supervisor_summary, generate_customer_email])
#
# # ----------------
# # LLM ORCHESTRATOR (MargDarshan Style)
# # ----------------
# ORCHESTRATOR_PROMPT = """
# You are intelligent ORCHESTRATOR for QA Pipeline.
#
# Available agents:
# TRIAGE_AGENT → Initial decision
# ANALYSIS_AGENT → Deep analysis + risk
# WRITER_AGENT → Standard review docs
# ESCALATION_AGENT → Critical handling
# SUMMARY_AGENT → Good call acknowledgment
# DONE → Complete
#
# Workflow:
# 1. Initial → TRIAGE_AGENT
# 2. "escalate" → ANALYSIS_AGENT → ESCALATION_AGENT
# 3. "needs_review" → ANALYSIS_AGENT → WRITER_AGENT
# 4. "ok" → SUMMARY_AGENT
# 5. All messages generated → DONE
#
# Current state: {state_summary}
#
# Return ONLY JSON:
# {{"next_action": "TRIAGE_AGENT|ANALYSIS_AGENT|WRITER_AGENT|ESCALATION_AGENT|SUMMARY_AGENT|DONE", "reason": "brief"}}
# """
#
#
# def llm_orchestrator(state: CallAgentState) -> str:
#     """LLM decides next agent like MargDarshan."""
#     state_summary = {
#         "phase": state.get("phase", "initial"),
#         "decision": state.get("decision", ""),
#         "risk_level": state.get("risk_level", ""),
#         "has_analysis": bool(state.get("analysis")),
#         "has_messages": bool(state.get("supervisor_message") and state.get("customer_message"))
#     }
#
#     response = client.chat.completions.create(
#         model=MODEL,
#         messages=[
#             {"role": "system", "content": ORCHESTRATOR_PROMPT.format(state_summary=json.dumps(state_summary))},
#         ],
#         temperature=0.1
#     )
#
#     decision = json.loads(response.choices[0].message.content)
#     print(f"🧠 ORCHESTRATOR: {decision['next_action']}")
#     return decision["next_action"]
#
#
# # ----------------
# # GRAPH NODES (Agent Executors)
# # ----------------
# def triage_node(state: CallAgentState):
#     print("🤖 TRIAGE_AGENT activated...")
#     result = TRIAGE_AGENT.invoke({
#         "input": f"Transcript: {state['transcript']}\nScore: {state['quality_score']}\nFlags: {state['review_reason']}"
#     })
#     decision = json.loads(result["output"]).get("decision", "ok")
#     return {"decision": decision, "activated_agents": ["triage_agent"]}
#
#
# def analysis_node(state: CallAgentState):
#     print("🔍 ANALYSIS_AGENT activated...")
#     result = ANALYSIS_AGENT.invoke({
#         "input": f"Analyze: {state['transcript']}"
#     })
#     return {"analysis": result["output"], "activated_agents": state["activated_agents"] + ["analysis_agent"]}
#
#
# def writer_node(state: CallAgentState):
#     print("✍️ WRITER_AGENT activated...")
#     result = WRITER_AGENT.invoke({
#         "input": f"Analysis: {state.get('analysis', '')}\nScore: {state['quality_score']}"
#     })
#     messages = json.loads(result["output"])
#     return {
#         "supervisor_message": messages.get("supervisor", ""),
#         "customer_message": messages.get("customer", ""),
#         "activated_agents": state["activated_agents"] + ["writer_agent"]
#     }
#
#
# def escalation_node(state: CallAgentState):
#     print("🚨 ESCALATION_AGENT activated...")
#     result = ESCALATION_AGENT.invoke({
#         "input": f"CRITICAL: {state.get('analysis', state['transcript'])}"
#     })
#     messages = json.loads(result["output"])
#     return {
#         "supervisor_message": messages.get("supervisor", ""),
#         "customer_message": messages.get("customer", ""),
#         "activated_agents": state["activated_agents"] + ["escalation_agent"]
#     }
#
#
# def summary_node(state: CallAgentState):
#     print("✅ SUMMARY_AGENT activated...")
#     result = SUMMARY_AGENT.invoke({
#         "input": f"Good call: {state['transcript'][:500]}"
#     })
#     messages = json.loads(result["output"])
#     return {
#         "supervisor_message": messages.get("supervisor", ""),
#         "customer_message": messages.get("customer", ""),
#         "activated_agents": state["activated_agents"] + ["summary_agent"]
#     }
#
#
#
# def route_based_on_llm(state: CallAgentState) -> str:
#     decision = llm_orchestrator(state)
#     routing = {
#         "TRIAGE_AGENT": "triage",
#         "ANALYSIS_AGENT": "analysis",
#         "WRITER_AGENT": "writer",
#         "ESCALATION_AGENT": "escalation",
#         "SUMMARY_AGENT": "summary",
#         "DONE": END
#     }
#     return routing.get(decision, END)
#
#
# # ----------------
# # BUILD GRAPH
# # ----------------
# def build_qa_graph():
#     graph = StateGraph(CallAgentState)
#
#     # Orchestrator entry
#     graph.add_node("ORCHESTRATOR", lambda s: s)
#
#     # LangChain Agent nodes
#     graph.add_node("triage", triage_node)
#     graph.add_node("analysis", analysis_node)
#     graph.add_node("writer", writer_node)
#     graph.add_node("escalation", escalation_node)
#     graph.add_node("summary", summary_node)
#
#     graph.set_entry_point("ORCHESTRATOR")
#
#     # LLM Orchestrator routing
#     graph.add_conditional_edges(
#         "ORCHESTRATOR",
#         route_based_on_llm,
#         {"triage": "triage", "analysis": "analysis", "writer": "writer",
#          "escalation": "escalation", "summary": "summary", END: END}
#     )
#
#     # Loop back after each agent
#     for node in ["triage", "analysis", "writer", "escalation", "summary"]:
#         graph.add_edge(node, "ORCHESTRATOR")
#
#     return graph.compile()
#
#
# # Global app
# call_agent_app = build_qa_graph()
#
#
# # Django helper
# def process_call_quality(transcript: str, quality_score: int = 50, review_reason: str = ""):
#     """Django view entry point."""
#     state = {
#         "transcript": transcript,
#         "sentiment": "",
#         "quality_score": quality_score,
#         "review_reason": review_reason,
#         "phase": "initial",
#         "decision": "",
#         "analysis": "",
#         "risk_level": "",
#         "supervisor_message": "",
#         "customer_message": "",
#         "activated_agents": [],
#         "retries": 0
#     }
#
#     result = call_agent_app.invoke(state, config={"recursion_limit": 25})
#     return result
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
#
