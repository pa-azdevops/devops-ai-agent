import streamlit as st
import requests
import json
import hashlib

st.set_page_config(page_title="DevOps AI Assistant", layout="wide")

# -------------------------
# SYSTEM PROMPT
# -------------------------
SYSTEM_PROMPT = """
You are a Senior DevOps Engineer.

Respond strictly in this format:

Problem:
Causes:
Debug Steps:
Commands:
Fix:
Prevention:
"""

# -------------------------
# CLASSIFIER (MULTI-CLOUD)
# -------------------------
def classify_query(query):
    q = query.lower()

    if "docker" in q or "compose" in q:
        return "docker"
    elif "kubernetes" in q or "k8s" in q:
        return "kubernetes"
    elif "aws" in q or "ec2" in q or "s3" in q:
        return "aws"
    elif "azure" in q:
        return "azure"
    elif "gcp" in q or "gke" in q:
        return "gcp"
    elif "pipeline" in q or "ci" in q:
        return "cicd"

    return "general"

# -------------------------
# PROMPT BUILDER
# -------------------------
def build_prompt(query):
    category = classify_query(query)

    if category == "docker":
        return f"Docker expert. Debug deeply:\n{query}"

    elif category == "kubernetes":
        return f"Kubernetes expert. Focus on pods, logs, services:\n{query}"

    elif category == "aws":
        return f"AWS expert. Focus on EC2, IAM, networking:\n{query}"

    elif category == "azure":
        return f"Azure expert. Focus on VM, networking:\n{query}"

    elif category == "gcp":
        return f"GCP expert. Focus on GKE, IAM:\n{query}"

    return f"{SYSTEM_PROMPT}\n\nUser Question:\n{query}"

# -------------------------
# DEBUG PROMPT
# -------------------------
def debug_prompt(query, logs=None, yaml=None):
    context = ""

    if logs:
        context += f"\nLogs:\n{logs[:1500]}"

    if yaml:
        context += f"\nYAML:\n{yaml[:1500]}"

    return f"""
You are a DevOps debugging expert.

Find root cause and fix.

Issue:
{query}

{context}
"""

# -------------------------
# STREAMING (FIXED)
# -------------------------
def stream_ollama(prompt):
    try:
        response = requests.post(
            "http://ollama:11434/api/chat",
            json={
                "model": "gemma:2b",
                "messages": [{"role": "user", "content": prompt}],
                "stream": True
            },
            stream=True,
            timeout=60
        )

        for line in response.iter_lines():
            if not line:
                continue

            try:
                data = json.loads(line.decode("utf-8"))

                if "message" in data and "content" in data["message"]:
                    yield data["message"]["content"]

                if data.get("done"):
                    break

            except:
                continue

    except:
        yield "⚠️ Error connecting to model"

# -------------------------
# CACHE
# -------------------------
cache = {}

def get_cache_key(query):
    return hashlib.md5(query.encode()).hexdigest()

# -------------------------
# AGENT
# -------------------------
def run_agent(query, logs=None, yaml=None):
    key = get_cache_key(query)

    if key in cache:
        yield cache[key]
        return

    if logs or yaml:
        prompt = debug_prompt(query, logs, yaml)
    else:
        prompt = build_prompt(query)

    output = ""

    for chunk in stream_ollama(prompt):
        output += chunk
        yield output

    cache[key] = output

# -------------------------
# UI
# -------------------------
st.title("🧠 DevOps AI Assistant")
st.caption("Multi-Cloud • Debug Faster • Fix Faster")

# Sidebar tools
st.sidebar.header("Debug Tools")
log_file = st.sidebar.file_uploader("Upload Logs")
yaml_file = st.sidebar.file_uploader("Upload YAML")

# Chat memory
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat
for msg in st.session_state.messages:
    st.chat_message(msg["role"]).write(msg["content"])

# Input
query = st.chat_input("Ask DevOps question...")

if query:
    st.session_state.messages.append({"role": "user", "content": query})
    st.chat_message("user").write(query)

    logs = log_file.read().decode("utf-8") if log_file else None
    yaml = yaml_file.read().decode("utf-8") if yaml_file else None

    placeholder = st.empty()
    output = ""

    for chunk in run_agent(query, logs, yaml):
        output = chunk
        placeholder.markdown(output)

    st.session_state.messages.append({"role": "assistant", "content": output})
