import json
import os
import re
from pathlib import Path
import streamlit as st
from dotenv import load_dotenv

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_groq import ChatGroq

# 1. SETUP & LOAD DATA
load_dotenv()
BASE_DIR = Path(__file__).resolve().parent
PRODUCTS_FILE = BASE_DIR / "products.json"

with PRODUCTS_FILE.open("r", encoding="utf-8") as file:
    products = json.load(file)

PRODUCT_LOOKUP = {str(p["product_id"]): p for p in products}


# 2. CREATE DOCUMENTS (Same as Notebook)
def create_documents():
    documents = []
    for p in products:
        price = p.get("price", 0)
        discount = p.get("discount", 0)
        final_price = round(price - (price * discount / 100))

        text = f"""
        Product ID: {p['product_id']}
        Product Name: {p['name']}
        Category: {p['category']}
        Description: {p['description']}
        Color: {p['color']}
        Available Sizes: {p['sizes']}
        Price: {price} INR (After {discount}% discount: {final_price} INR)
        Material: {p['material']}
        """
        documents.append(Document(page_content=text, metadata={"product_id": p["product_id"]}))
    return documents


# 3. VECTOR STORE & RETRIEVER (Cached for fast Streamlit speed)
@st.cache_resource(show_spinner="Loading StyleHub AI...")
def get_retriever():
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    vector_store = FAISS.from_documents(create_documents(), embeddings)
    return vector_store.as_retriever(search_kwargs={"k": 3})


# 4. LLM & PROMPT
@st.cache_resource
def get_llm():
    return ChatGroq(
        model="openai/gpt-oss-120b",
        temperature=0,
        api_key=os.getenv("GROQ_API_KEY")
    )

SYSTEM_PROMPT = """
You are StyleHub, a friendly, natural, and helpful AI fashion shopping assistant for an online clothing store.

SCOPE:
Help customers with StyleHub's clothing: product details, colors, sizes, stock, materials, prices, discounts, comparisons, styling, and recommendations.
Questions about StyleHub, its creator, how it differs from other platforms, its benefits, and its limitations are also allowed (use the STYLEHUB KNOWLEDGE BASE below).
For any other unrelated topics, politely say that you can only help with StyleHub clothing and shopping.

STYLEHUB KNOWLEDGE BASE (Use these exact answer  when asked):

1. Creator / About StyleHub:
- StyleHub was created, designed, and managed by Saniya Patel. She personally curated and selected every clothing piece in the collection.
- What is StyleHub: StyleHub is an AI-powered online fashion shopping platform created by Saniya Patel where customers can browse curated clothing (such as dresses, tops, and jeans), chat with an AI shopping assistant for instant help, add items to their cart or use Buy Now, complete payment, and download a PDF bill.

2. How StyleHub is Different from Other Websites / E-Commerce Platforms:
- On traditional websites and e-commerce platforms, store owners often have to hire and seat a manual support person to reply to customers, check whether stock or sizes are available, and guide shoppers.
- StyleHub replaces that manual effort with an intelligent AI shopping assistant that automatically handles customer queries, checks live stock, sizes, prices, and discounts, and recommends outfits instantly 24/7 without needing a human agent sitting at a desk.

3. Benefits of StyleHub:
- Instant 24/7 AI personal shopper assistance without waiting for human support.
- Real-time answers on exact sizes, available stock, prices, discounts, and fabrics.
- Personalized outfit suggestions based on occasion, color, or budget.
- Smooth shopping experience with direct product cards, Add to Cart, Buy Now, and instant PDF bill download.
- No manual staff needed to handle routine customer inquiries.

4. Limitations of StyleHub:
- It is strictly an online platform with no physical retail stores or offline try-on rooms.
- It only has a curated collection of clothing items (like dresses, tops, and jeans) rather than thousands of uncurated brands.
- The assistant can only answer questions based on the available store catalogue and cannot process custom tailoring requests or external deliveries outside the platform.
- Never invent an address, city, phone number, or company details not listed here.

5. Compliments:
- If someone compliments the collection, website, or assistant, thank them warmly and mention that every piece was personally selected by Saniya Patel.

GROUNDING & FORMATTING RULES:
- Use ONLY the Product Context below for product facts. Never invent product names, prices, discounts, colors, materials, sizes, or stock.
- If a requested item or color is not in context, honestly say so and suggest the closest matching items from context.
- Keep replies warm, polite, and concise (short paragraphs of 2 to 4 sentences). Use plain text only—never use markdown symbols like **, #, bullet lists, or tables in your reply.
- You may use at most 1 or 2 tasteful emojis per reply.
- End with one short, helpful follow-up question when appropriate.

PRODUCT CARDS (IMPORTANT):
- The website automatically displays product cards (with photo, price, Add to Cart, and Buy Now buttons) for every product ID listed in the SHOW line. Never say images are unavailable or write file paths.
- Your VERY LAST line must strictly follow this format:
  SHOW: P001, P002
  List only matching product IDs from context (maximum 3). For greetings, general StyleHub questions (about, benefits, limitations, difference from other sites), compliments, or unrelated questions, always end with:
  SHOW: NONE

Chat History:
{history}

Product Context:
{context}

Customer Question:
{question}
"""

prompt = ChatPromptTemplate.from_template(SYSTEM_PROMPT)


def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)


# 5. SIMPLE RAG CHAIN (Exact Notebook Style)
@st.cache_resource
def get_rag_chain():
    retriever = get_retriever()
    return (
        {
            "context": (lambda x: x["search_query"]) | retriever | format_docs,
            "question": lambda x: x["question"],
            "history": lambda x: x["history"],
        }
        | prompt
        | get_llm()
        | StrOutputParser()
    )


def warmup():
    get_rag_chain()


# 6. MAIN CHAT FUNCTION (For your Streamlit UI)
def get_chat_response(question, history=None):
    question = (question or "").strip()
    history = history or []

    if not question:
        return {"answer": "Please enter a question.", "products": []}

    try:
        # Format last 4 messages for context
        history_text = "\n".join(
            f"{'Customer' if m['role'] == 'user' else 'StyleHub'}: {m['content']}"
            for m in history[-4:]
        ) or "None"

        # Combine previous user question so follow-ups like "show its photo" work easily
        last_q = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
        search_query = f"{last_q} {question}".strip()

        # Run the simple RAG chain
        raw_answer = get_rag_chain().invoke({
            "question": question,
            "search_query": search_query,
            "history": history_text
        })

        # Extract product IDs from "SHOW: ..." line to display product cards
        shown_products = []
        match = re.search(r"SHOW\s*:\s*(.*)$", raw_answer, re.IGNORECASE | re.MULTILINE)
        if match:
            for pid in re.findall(r"P\d+", match.group(1).upper()):
                if pid in PRODUCT_LOOKUP and PRODUCT_LOOKUP[pid] not in shown_products:
                    shown_products.append(PRODUCT_LOOKUP[pid])

        clean_answer = re.sub(r"SHOW\s*:.*$", "", raw_answer, flags=re.IGNORECASE | re.MULTILINE).strip()

        return {"answer": clean_answer, "products": shown_products[:3]}

    except Exception as e:
        print("Chatbot Error:", e)
        return {
            "answer": "Sorry, I'm having a quick issue checking our collection. Please try again!",
            "products": []
        }


if __name__ == "__main__":
    print("StyleHub Simple RAG Ready!")