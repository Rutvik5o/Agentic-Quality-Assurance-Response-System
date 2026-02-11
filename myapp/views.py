import os
import json
import joblib
import whisper
import pandas as pd
from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_http_methods
from django.db.models import Count, Avg
from django.http import JsonResponse
from django.core.mail import send_mail, send_mass_mail
from .admin import call_agent_app
from .models import EmployeeMetrics

# --- CONFIG ---
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
SENTIMENT_MODEL_PATH = os.path.join(CURRENT_DIR, "sentiment_model.pkl")
TOPIC_MODEL_PATH = os.path.join(CURRENT_DIR, "topic_model.pkl")

# --- LOAD MODELS ---
sentiment_model = None
topic_model = None
try:
    sentiment_model = joblib.load(SENTIMENT_MODEL_PATH)
    topic_model = joblib.load(TOPIC_MODEL_PATH)
    print("✅ ML Models loaded.")
except:
    print("⚠️ ML Models missing. Using fallback.")

model = whisper.load_model("small")


# --- HELPER FUNCTIONS ---
def analyze_sentiment(text):
    if not text: return "NEUTRAL", 0.0, "Unknown"
    if sentiment_model:
        try:
            label = sentiment_model.predict([text])[0]
            conf = round(float(max(sentiment_model.predict_proba([text])[0])), 2)
            if conf < 0.45: label = "NEUTRAL"
            return label, conf, "General"
        except:
            pass
    return "NEUTRAL", 0.0, "General"


def quality_score(text, sentiment, confidence=0.5):
    score = 70.0
    if sentiment == "POSITIVE":
        score += (20 if confidence > 0.8 else 10)
    elif sentiment == "NEGATIVE":
        score -= (30 if confidence > 0.8 else 15)
    if len(text) < 50: score -= 10
    return int(max(0, min(100, score)))


def fix_text(text): return text.replace("**", "").strip() if text else ""


def transcribe_audio(f):
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        for chunk in f.chunks(): tmp.write(chunk)
        tmp_name = tmp.name
    res = model.transcribe(tmp_name)
    os.unlink(tmp_name)
    return res["text"]


# ==========================================
# 1. DASHBOARD VIEW (Analytics)
# ==========================================
@require_http_methods(["GET"])
def dashboard_view(request):
    total_calls = EmployeeMetrics.objects.count()
    avg_score = EmployeeMetrics.objects.aggregate(Avg('quality_score'))['quality_score__avg'] or 0

    # Graphs Data
    sent_data = EmployeeMetrics.objects.values('sentiment').annotate(count=Count('sentiment'))
    sent_labels = [s['sentiment'] for s in sent_data]
    sent_counts = [s['count'] for s in sent_data]

    recent = EmployeeMetrics.objects.order_by('-id')[:10:-1]
    score_labels = [f"Call {c.id}" for c in recent]
    score_data = [c.quality_score for c in recent]

    # Recent Activity Table
    recent_activity = EmployeeMetrics.objects.order_by('-id')[:5]

    context = {
        "page": "dashboard",
        "total_calls": total_calls,
        "avg_score": round(avg_score, 1),
        "chart_sent_labels": json.dumps(sent_labels),
        "chart_sent_counts": json.dumps(sent_counts),
        "chart_score_labels": json.dumps(score_labels),
        "chart_score_data": json.dumps(score_data),
        "recent_activity": recent_activity
    }
    return render(request, "dashboard.html", context)


# ==========================================
# 2. INDIVIDUAL VIEW (Live Intercept)
# ==========================================
@require_http_methods(["GET", "POST"])
def individual_view(request):
    result = None
    error = None
    form_data = {"call_id": "AIDTM-001", "channel": "text"}
    history = request.session.get("history", [])

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "send_customer_email":
            email = request.POST.get("customer_email")
            msg = request.POST.get("customer_message")
            if email and msg:
                try:
                    send_mail("Support Follow-up", msg, settings.DEFAULT_FROM_EMAIL, [email], fail_silently=False)
                    error = "✅ Email sent successfully!"
                except Exception as e:
                    error = f"Email failed: {e}"

        elif action == "clear_history":
            request.session["history"] = []
            history = []

        elif action == "analyze":
            call_id = request.POST.get("call_id")
            name = request.POST.get("customer_name", "")
            email = request.POST.get("customer_email", "")
            channel = request.POST.get("channel")
            transcript = request.POST.get("transcript", "").strip()
            audio_file = request.FILES.get("audio_file")

            form_data.update(
                {"call_id": call_id, "customer_name": name, "customer_email": email, "transcript": transcript,
                 "channel": channel})

            if channel == "audio" and audio_file:
                try:
                    transcript = transcribe_audio(audio_file)
                    form_data["transcript"] = transcript
                except Exception as e:
                    error = f"Transcription failed: {e}"

            if transcript and not error:
                sent, conf, _ = analyze_sentiment(transcript)
                score = quality_score(transcript, sent, conf)
                reasons = []
                if score < 40: reasons.append("CRITICAL")
                if sent == "NEGATIVE": reasons.append("NEGATIVE")
                review_reason = ", ".join(reasons) if reasons else "OK"

                try:
                    out = call_agent_app.invoke({
                        "transcript": transcript, "sentiment": sent, "quality_score": score,
                        "review_reason": review_reason, "activated_agents": []
                    })
                    sup = fix_text(out.get("supervisor_message", ""))
                    cust = fix_text(out.get("customer_message", ""))
                    path = out.get("activated_agents", [])
                except:
                    sup = "AI Error";
                    cust = "";
                    path = ["fallback"]

                result = {
                    "call_id": call_id, "customer_name": name, "customer_email": email,
                    "sentiment": sent, "quality_score": score,
                    "supervisor_summary": sup, "customer_message": cust, "agent_path": path
                }

                history.insert(0, {"call_id": call_id, "sentiment": sent, "quality_score": score})
                request.session["history"] = history[:10]
                EmployeeMetrics.objects.create(
                    call_id=call_id, customer_name=name, customer_email=email,
                    sentiment=sent, quality_score=score, supervisor_summary=sup
                )

    return render(request, "individual.html",
                  {"result": result, "history": history, "form_data": form_data, "error": error})


# ==========================================
# 3. EMPLOYEE VIEW (Batch Processor)
# ==========================================
@require_http_methods(["GET", "POST"])
def employee_view(request):
    rows = request.session.get("employee_rows", [])
    context = {"rows": rows, "error": None, "sent_count": 0}

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "upload":
            f = request.FILES.get("excel_file")
            if f:
                try:
                    df = pd.read_excel(f)
                    df.columns = df.columns.str.lower()
                    new_rows = []
                    for _, row in df.iterrows():
                        transcript = str(row.get("transcript", "")).strip()
                        if not transcript: continue

                        sent, conf, _ = analyze_sentiment(transcript)
                        score = quality_score(transcript, sent, conf)

                        try:
                            out = call_agent_app.invoke({
                                "transcript": transcript, "sentiment": sent, "quality_score": score,
                                "review_reason": "Batch", "activated_agents": []
                            })
                            sup = fix_text(out.get("supervisor_message", ""))
                            cust = fix_text(out.get("customer_message", ""))
                        except:
                            sup = "Error";
                            cust = ""

                        new_rows.append({
                            "name": row.get("name", "Unknown"), "email": row.get("email", ""),
                            "sentiment": sent, "quality_score": score,
                            "supervisor_summary": sup, "customer_message": cust, "status": "Ready"
                        })
                        EmployeeMetrics.objects.create(call_id="BATCH", sentiment=sent, quality_score=score)

                    request.session["employee_rows"] = new_rows
                    context["rows"] = new_rows
                except Exception as e:
                    context["error"] = f"Upload failed: {e}"

        elif action == "send_one":
            idx = int(request.POST.get("row_index", -1))
            updated_msg = request.POST.get("updated_message", "").strip()
            if 0 <= idx < len(rows):
                rows[idx]["customer_message"] = updated_msg
                email = rows[idx].get("email")
                if email:
                    try:
                        send_mail("Support Update", updated_msg, settings.DEFAULT_FROM_EMAIL, [email],
                                  fail_silently=False)
                        rows[idx]["status"] = "Sent"
                    except Exception as e:
                        rows[idx]["status"] = "Error"
                        context["error"] = str(e)
                request.session["employee_rows"] = rows
                context["rows"] = rows

        elif action == "send_all":
            emails = []
            for i, r in enumerate(rows):
                if r["status"] == "Ready" and r["email"]:
                    emails.append(("Support Update", r["customer_message"], settings.DEFAULT_FROM_EMAIL, [r["email"]]))
                    rows[i]["status"] = "Sent"
            if emails: send_mass_mail(emails, fail_silently=True)
            request.session["employee_rows"] = rows
            context["rows"] = rows
            context["sent_count"] = len(emails)

        elif action == "clear_batch":
            request.session["employee_rows"] = []
            context["rows"] = []

    return render(request, "employee.html", context)


def test_gmail(request):
    return JsonResponse({"status": "ok"})