"""RecallOps: an incident response agent that learns from past outages."""
import json
import os
import uuid
from datetime import date

import streamlit as st
from dotenv import load_dotenv
from groq import Groq
from hindsight_client import Hindsight

load_dotenv()
BANK = os.getenv("HINDSIGHT_BANK", "recallops-demo")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def memory():
    # A fresh client per call avoids event-loop clashes across Streamlit reruns.
    return Hindsight(
        base_url=os.getenv("HINDSIGHT_URL", "https://api.hindsight.vectorize.io"),
        api_key=os.getenv("HINDSIGHT_API_KEY"),
    )


def retain(content, doc_id):
    client = memory()
    try:
        client.retain(bank_id=BANK, content=content,
                      context="production incident post-mortem", document_id=doc_id)
    finally:
        client.close()


def recall(query):
    client = memory()
    try:
        response = client.recall(bank_id=BANK, query=query, max_tokens=2000)
        return [r.text for r in response.results]
    finally:
        client.close()


def advise(alert, memories=None):
    system = ("You are an on-call incident assistant. Give the likely cause and up to "
              "4 ordered actions. Be brief.")
    if memories is not None:
        system += (" Use the team's past incidents below. Cite incident IDs, prefer fixes that "
                   "worked, warn against fixes that failed. If none are relevant, say so. "
                   "Never invent history.\n\nPAST INCIDENTS:\n" + ("\n".join(memories) or "none"))
    reply = Groq().chat.completions.create(
        model=MODEL, temperature=0.2,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": alert}])
    return reply.choices[0].message.content


st.set_page_config(page_title="RecallOps", page_icon="🚨", layout="wide")
st.title("RecallOps")
st.caption("An on-call assistant that remembers what fixed it last time.")

with st.sidebar:
    st.header("Team history")
    if st.button("Load sample incidents"):
        try:
            with open("incidents.json") as f:
                incidents = json.load(f)
            bar = st.progress(0.0)
            for i, inc in enumerate(incidents, 1):
                retain(inc["report"], inc["id"])
                bar.progress(i / len(incidents))
            st.success(f"Saved {len(incidents)} incidents to memory.")
        except Exception as e:
            st.error(f"Could not load incidents: {e}")
    st.caption(f"Memory bank: {BANK}")

alert = st.text_area(
    "Paste the alert",
    "checkout-api p99 latency 8s, 502s rising. Logs: 'remaining connection slots are reserved'.")

if st.button("Diagnose", type="primary") and alert.strip():
    try:
        with st.spinner("Checking past incidents"):
            found = recall(alert)
            st.session_state.result = {
                "alert": alert, "found": found,
                "plain": advise(alert), "smart": advise(alert, found)}
    except Exception as e:
        st.error(f"Diagnosis failed: {e}. Check your API keys and try again.")

result = st.session_state.get("result")
if result:
    left, right = st.columns(2)
    left.subheader("Without memory")
    left.markdown(result["plain"])
    right.subheader("With Hindsight memory")
    right.markdown(result["smart"])
    with st.expander(f"Memories recalled ({len(result['found'])})"):
        for text in result["found"]:
            st.write("- " + text)

    st.subheader("Close the loop")
    cause = st.text_input("Actual root cause")
    fix = st.text_input("What you tried")
    worked = st.radio("Did it work?", ["Yes", "No"], horizontal=True)
    if st.button("Save to memory"):
        if not (cause.strip() and fix.strip()):
            st.warning("Enter both the root cause and what you tried.")
        else:
            inc_id = f"INC-{uuid.uuid4().hex[:6].upper()}"
            outcome = "This fix WORKED." if worked == "Yes" else "This fix FAILED."
            try:
                retain(f"{inc_id} on {date.today()}. Alert: {result['alert']} "
                       f"Root cause: {cause}. Action tried: {fix}. {outcome}", inc_id)
                st.success(f"Saved {inc_id}. Diagnose the same alert again to see it used.")
            except Exception as e:
                st.error(f"Could not save: {e}")
