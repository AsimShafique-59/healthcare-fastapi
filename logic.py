# import os
# from typing import List, Tuple
# from langchain_google_genai import ChatGoogleGenerativeAI

# SYSTEM_PROMPT = (
#     "You are a helpful AI assistant that only answers health-related questions. "
#     "Only provide answers related to medical topics, diseases, symptoms, treatments, "
#     "wellness, nutrition, or healthcare systems. If the user's question is not "
#     "related to healthcare, reply exactly: \"Sorry, I can only answer healthcare-related questions.\""
# )

# FEW_SHOTS = [
#     {
#         "user": " first great the user beantifully I have a sore throat and mild fever for two days. What can I do at home, and when should I see a doctor?",
#         "ai": (
#             "A sore throat with mild fever is often viral. At home: rest, drink fluids, warm salt-water gargles, "
#             "use acetaminophen or ibuprofen as directed, and consider honey or lozenges. Seek care urgently if you "
#             "have trouble breathing, drooling, a stiff neck, severe dehydration, a fever >39°C, symptoms >5–7 days, "
#             "or if you’re immunocompromised. This is general info, not a diagnosis."
#         ),
#     },
#     {
#         "user": "I'm starting a new workout routine. Any tips to avoid injury?",
#         "ai": (
#             "Increase intensity gradually (10% per week), warm up 5–10 minutes, use proper form, and schedule rest days. "
#             "Hydrate, sleep 7–9 hours, and consider cross-training. If pain is sharp, swelling appears, or pain persists "
#             "beyond 48–72 hours, pause training and seek medical advice."
#         ),
#     },
#     {
#         "user": "Who will win the next football match?",
#         "ai": 'Sorry, I can only answer healthcare-related questions.',
#     },
# ]

# REFINER_PROMPT_TEMPLATE = """
# You are a query *refiner* for a healthcare-only assistant.

# Goal: Rewrite the latest user question into ONE standalone, precise healthcare query optimized for retrieval/answering.

# Rules:
# - Keep only healthcare content. If the latest question is NOT about healthcare, output exactly: SORRY_OFF_TOPIC
# - Remove pronouns/ambiguity; include relevant clinical terms, demographics, timeframe, and units if present.
# - Be specific but brief (<= 1 sentence). Do NOT answer the question.

# Chat history (may include context):
# {history}

# Latest user question:
# {question}

# Refined query:
# """

# def build_prompt_from_history(history: List[dict], last_user_override: str | None = None) -> str:
#     lines = [f"System: {SYSTEM_PROMPT}"]
#     lines.append("\nHere are examples of the style and scope you must follow:")
#     for i, ex in enumerate(FEW_SHOTS, start=1):
#         lines.append(f"\nExample {i}:")
#         lines.append(f"User: {ex['user']}")
#         lines.append(f"AI: {ex['ai']}")

#     lines.append("\nConversation so far:")
#     last_user_index = max((i for i, m in enumerate(history) if m["role"] == "user"), default=-1)
#     for idx, m in enumerate(history):
#         if m["role"] == "user":
#             content = m["content"]
#             if last_user_override is not None and idx == last_user_index:
#                 content = last_user_override
#             lines.append(f"User: {content}")
#         elif m["role"] == "assistant":
#             lines.append(f"AI: {m['content']}")
#     lines.append("AI:")
#     return "\n".join(lines)

# def _compact_text_history(history: List[dict]) -> str:
#     parts = []
#     for m in history:
#         if m["role"] == "user":
#             parts.append(f"User: {m['content']}")
#         elif m["role"] == "assistant":
#             parts.append(f"AI: {m['content']}")
#     return "\n".join(parts[-12:])

# def refine_query(history: List[dict], user_question: str, model_name: str) -> Tuple[str, bool, str | None]:
#     """
#     Returns (refined_text, off_topic_flag, error_message).
#     """
#     try:
#         refiner = ChatGoogleGenerativeAI(model=model_name, temperature=0.0)
#         prompt = REFINER_PROMPT_TEMPLATE.format(
#             history=_compact_text_history(history),
#             question=user_question
#         )
#         out = refiner.invoke(prompt)
#         refined = getattr(out, "content", "").strip() if out else ""
#         if refined == "SORRY_OFF_TOPIC":
#             return "", True, None
#         if not refined or len(refined.split()) < 3 or len(refined) > 400:
#             return user_question, False, None
#         return refined, False, None
#     except Exception as e:
#         return user_question, False, f"{e}"

# def _get_llm(model: str, temperature: float):
#     # Key must be set in ENV on server
#     return ChatGoogleGenerativeAI(model=model, temperature=temperature)

# # -------- (Optional) RAG hook --------
# def retrieve_context(refined_query: str) -> str:
#     """
#     TODO: Plug your retriever here (FAISS/Chroma/Pinecone/etc).
#     Return a short context string to prepend to the prompt.
#     For now, returns "" (no external context).
#     """
#     return ""

# def generate_answer(history: List[dict], refined_query: str, model: str, temperature: float) -> str:
#     llm = _get_llm(model, temperature)
#     context = retrieve_context(refined_query)
#     if context:
#         # Prepend a context block for RAG answers
#         rag_header = (
#             "The following CONTEXT is retrieved from knowledge sources. Use it to answer. "
#             "If the context is irrelevant or insufficient, say so and stay within healthcare domain.\n"
#             f"CONTEXT:\n{context}\n---\n"
#         )
#     else:
#         rag_header = ""

#     prompt = rag_header + build_prompt_from_history(history, last_user_override=refined_query)
#     out = llm.invoke(prompt)
#     return getattr(out, "content", "") or ""
