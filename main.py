# main.py
import os
from typing import List, Tuple, Literal, Optional
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

# 👇 Import prompts from separate file
from prompts import SYSTEM_PROMPT, FEW_SHOTS, REFINER_PROMPT_TEMPLATE

# -------- ENV --------
load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise RuntimeError("GOOGLE_API_KEY missing in environment")
os.environ["GOOGLE_API_KEY"] = api_key  # make sure SDK sees it

# -------- LOGIC --------
def build_prompt_from_history(history: List[dict], last_user_override: str | None = None) -> str:
    lines = [f"System: {SYSTEM_PROMPT}"]
    lines.append("\nHere are examples of the style and scope you must follow:")
    for i, ex in enumerate(FEW_SHOTS, start=1):
        lines.append(f"\nExample {i}:")
        lines.append(f"User: {ex['user']}")
        lines.append(f"AI: {ex['ai']}")

    lines.append("\nConversation so far:")
    last_user_index = max((i for i, m in enumerate(history) if m["role"] == "user"), default=-1)
    for idx, m in enumerate(history):
        if m["role"] == "user":
            content = m["content"]
            if last_user_override is not None and idx == last_user_index:
                content = last_user_override
            lines.append(f"User: {content}")
        elif m["role"] == "assistant":
            lines.append(f"AI: {m['content']}")
    lines.append("AI:")
    return "\n".join(lines)

def _compact_text_history(history: List[dict]) -> str:
    parts = []
    for m in history:
        if m["role"] == "user":
            parts.append(f"User: {m['content']}")
        elif m["role"] == "assistant":
            parts.append(f"AI: {m['content']}")
    return "\n".join(parts[-12:])

def refine_query(history: List[dict], user_question: str, model_name: str) -> Tuple[str, bool, Optional[str]]:
    """Returns (refined_text, off_topic_flag, error_message)."""
    try:
        refiner = ChatGoogleGenerativeAI(model=model_name, temperature=0.0)
        prompt = REFINER_PROMPT_TEMPLATE.format(
            history=_compact_text_history(history),
            question=user_question
        )
        out = refiner.invoke(prompt)
        refined = getattr(out, "content", "").strip() if out else ""

        # New control tokens from prompts.py
        if refined == "SORRY_OFF_TOPIC":
            return "", True, None
        if refined == "GREETING_ONLY":
            # Keep original message; SYSTEM_PROMPT handles greeting flow
            return user_question, False, None

        # Fallback if refiner output is too short/long or empty
        if not refined or len(refined.split()) < 3 or len(refined) > 400:
            return user_question, False, None

        return refined, False, None
    except Exception as e:
        return user_question, False, f"{e}"

def _get_llm(model: str, temperature: float):
    return ChatGoogleGenerativeAI(model=model, temperature=temperature)

# ---- RAG hook (stub) ----
def retrieve_context(refined_query: str) -> str:
    # TODO: plug FAISS/Chroma/Pinecone and return a short context string
    return ""

def generate_answer(history: List[dict], refined_query: str, model: str, temperature: float) -> str:
    llm = _get_llm(model, temperature)
    context = retrieve_context(refined_query)
    rag_header = (
        "The following CONTEXT is retrieved from knowledge sources. Use it to answer. "
        "If the context is irrelevant or insufficient, say so and stay within healthcare domain.\n"
        f"CONTEXT:\n{context}\n---\n"
    ) if context else ""
    prompt = rag_header + build_prompt_from_history(history, last_user_override=refined_query)
    out = llm.invoke(prompt)
    return getattr(out, "content", "") or ""

# -------- FASTAPI APP --------
app = FastAPI(title="Healthcare RAG API (single-file)", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # tighten in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Role = Literal["user", "assistant"]

class Message(BaseModel):
    role: Role
    content: str

class ChatRequest(BaseModel):
    history: List[Message]
    user_input: str
    model: str = "gemini-2.5-flash-lite"
    temperature: float = 0.2
    use_refine: bool = True

class ChatResponse(BaseModel):
    answer: str
    refined_query: Optional[str] = None
    off_topic: bool = False
    refiner_error: Optional[str] = None

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    history = [m.model_dump() for m in req.history]
    if not history or history[-1]["role"] != "user":
        history.append({"role": "user", "content": req.user_input})

    refined = req.user_input
    off_topic = False
    ref_err = None
    if req.use_refine:
        refined, off_topic, ref_err = refine_query(history, req.user_input, req.model)

    if off_topic:
        # Friendly decline for non-health topics
        return ChatResponse(
            answer=(
                "I'm here for health-related questions only, so I'm not able to help with that topic. "
                "If you have a health question, I'm happy to help."
            ),
            off_topic=True
        )

    answer = generate_answer(history, refined, req.model, req.temperature)
    return ChatResponse(
        answer=answer,
        refined_query=refined if refined != req.user_input else None,
        refiner_error=ref_err
    )
