import time
import uuid
import os
import requests
import streamlit as st

# -------- Config --------
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")
st.set_page_config(page_title="Healthcare AI Chat (Gemini)", layout="wide", initial_sidebar_state="expanded")

SYSTEM_BANNER = "This assistant only answers healthcare-related questions. Off-topic questions will be declined."

# ---------- Sidebar ----------
st.sidebar.title("🩺 Healthcare Assistant")
st.sidebar.caption(SYSTEM_BANNER)
model = st.sidebar.text_input("Gemini model", value="gemini-1.5-flash")
temperature = st.sidebar.slider("Temperature", 0.0, 1.0, 0.2, 0.05)
use_refine = st.sidebar.checkbox("Refine queries (beta)", value=True)
show_refined = st.sidebar.checkbox("Show refined query in chat", value=True)
st.sidebar.text_input("Backend URL", BACKEND_URL, key="__backend_url", disabled=True)
st.sidebar.markdown("---")

def new_chat_name(n: int) -> str:
    ts = time.strftime("%H:%M")
    return f"Chat {n} • {ts}"

def create_empty_chat(name: str):
    return {"name": name, "messages": []}

def ensure_state():
    if "chats" not in st.session_state:
        chat_id = str(uuid.uuid4())
        st.session_state.chats = {chat_id: create_empty_chat(new_chat_name(1))}
        st.session_state.active_chat_id = chat_id
        st.session_state.chat_counter = 1

ensure_state()

# New chat
if st.sidebar.button("➕ New chat", use_container_width=True):
    st.session_state.chat_counter += 1
    chat_id = str(uuid.uuid4())
    st.session_state.chats[chat_id] = create_empty_chat(new_chat_name(st.session_state.chat_counter))
    st.session_state.active_chat_id = chat_id
    st.rerun()

# Chat switcher
chat_options = [(cid, data["name"]) for cid, data in st.session_state.chats.items()]
ids = [cid for cid, _ in chat_options]
names = [nm for _, nm in chat_options]
current_idx = ids.index(st.session_state.active_chat_id) if st.session_state.active_chat_id in ids else 0

selected_name = st.sidebar.selectbox("Chats", names, index=current_idx)
new_active_id = ids[names.index(selected_name)]
if new_active_id != st.session_state.active_chat_id:
    st.session_state.active_chat_id = new_active_id
    st.rerun()

current_chat = st.session_state.chats[st.session_state.active_chat_id]
new_name = st.sidebar.text_input("Rename current chat", value=current_chat["name"])
if new_name.strip() and new_name != current_chat["name"]:
    current_chat["name"] = new_name

cols = st.sidebar.columns(2)
if cols[0].button("🧹 Clear", use_container_width=True):
    current_chat["messages"] = []
    st.rerun()
if cols[1].button("🗑️ Delete", use_container_width=True):
    if len(st.session_state.chats) > 1:
        del st.session_state.chats[st.session_state.active_chat_id]
        st.session_state.active_chat_id = next(iter(st.session_state.chats.keys()))
        st.rerun()
    else:
        st.sidebar.warning("You need at least one chat.")

# -------- Main area: show history --------
active_chat = st.session_state.chats[st.session_state.active_chat_id]
for m in active_chat["messages"]:
    with st.chat_message("user" if m["role"] == "user" else "assistant"):
        st.markdown(m["content"])

# -------- Input --------
user_input = st.chat_input("Ask a health-related question...")
if user_input:
    # Append locally
    active_chat["messages"].append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    try:
        payload = {
            "history": active_chat["messages"],
            "user_input": user_input,
            "model": model,
            "temperature": temperature,
            "use_refine": use_refine
        }
        r = requests.post(f"{BACKEND_URL}/chat", json=payload, timeout=120)
        r.raise_for_status()
        data = r.json()
        answer = data.get("answer", "No answer")
        refined = data.get("refined_query")
        ref_err = data.get("refiner_error")

        with st.chat_message("assistant"):
            if show_refined and refined:
                st.markdown(f"*Refined query:* _{refined}_")
            if ref_err:
                st.markdown(f"*Refiner note:* {ref_err}")
            st.markdown(answer)

        active_chat["messages"].append({"role": "assistant", "content": answer})

    except Exception as e:
        with st.chat_message("assistant"):
            st.error(f"❌ Backend error: {e}")
        active_chat["messages"].append({"role": "assistant", "content": f"❌ Backend error: {e}"})
