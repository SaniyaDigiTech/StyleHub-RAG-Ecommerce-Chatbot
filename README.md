# 🛍️ StyleHub — AI-Powered E-Commerce RAG Chatbot

An AI-powered clothing e-commerce application that combines online shopping with a conversational AI assistant to make product discovery more interactive and convenient.

StyleHub allows users to explore clothing products and ask product-related questions through an AI-powered chatbot. The chatbot is designed to generate answers based on available product information, helping reduce unsupported product claims.

---

## ✨ Overview

Traditional e-commerce platforms require customers to manually browse product listings, categories, and descriptions.

StyleHub introduces a conversational shopping experience where users can interact with an AI assistant to ask questions about available products.

The goal is to make online clothing discovery easier, more interactive, and more user-friendly.

---

## 🚀 Features

- 🤖 AI-powered product chatbot
- 🔎 Retrieval-Augmented Generation (RAG)
- 🛍️ Clothing product catalog
- 💬 Conversational product discovery
- 🔐 User registration and login
- 🛒 Shopping cart functionality
- 💳 Checkout flow
- 🧾 PDF invoice generation
- 📦 Product-information-based responses

---

## 🧠 RAG-Based Product Assistance

StyleHub uses a Retrieval-Augmented Generation (RAG) approach for product-related conversations.

Instead of relying entirely on the language model's general knowledge, the chatbot uses relevant information retrieved from the available product data to generate responses.

### How it works

1. A user asks a product-related question.
2. The question is processed by the chatbot.
3. Relevant product information is retrieved from the available data source.
4. Retrieved information is provided to the language model as context.
5. The model generates a conversational response based on the provided context.

The system is designed to reduce unsupported product information and avoid guessing when relevant information is unavailable.

> AI responses are not guaranteed to be completely hallucination-free.

---

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| Python | Application logic and integration |
| Streamlit | Web application interface |
| LangChain | Chatbot and RAG integration |
| Groq / LLM | Language model integration |
| FAISS | Vector retrieval, if configured in the project |
| SQLite | User and database-related functionality |
| JSON | Product information source |
| PDF Generation | Invoice generation |

---

## 🏗️ Application Features

### AI Shopping Assistant
Users can ask product-related questions through a conversational interface.

### Product Discovery
Users can explore clothing products through the application's product catalog and chatbot.

### User Authentication
The application provides login and signup functionality.

### Shopping Cart
Users can add products to their shopping cart and interact with the checkout flow.

### Invoice Generation
The application includes PDF invoice-generation functionality.

---

## 🎯 Project Goals

- Explore the practical integration of AI into e-commerce.
- Implement a conversational product-discovery experience.
- Apply RAG to product-related question answering.
- Integrate a chatbot into an interactive web application.
- Combine AI functionality with shopping features.

---

## ⚠️ Limitations

- Chatbot responses depend on the quality and availability of product information.
- AI responses may occasionally be inaccurate.
- Product availability depends on the information accessible to the system.
- Real-time inventory synchronization may not be available.
- Advanced personalization may not be implemented.
- Payment functionality may be simulated rather than connected to a real payment provider.

---
## 👩‍💻 Project

StyleHub — AI-Powered E-Commerce RAG Chatbot

Built to explore the integration of AI and conversational product discovery into an e-commerce experience.

---

## 📌 Disclaimer

StyleHub is a development project designed to demonstrate AI-assisted product discovery and e-commerce functionality.

AI-generated responses may not always be accurate. Product-related answers depend on the information available to the application.

