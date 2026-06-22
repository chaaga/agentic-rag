# ============================================================
# RAG (Retrieval Augmented Generation) - Stuffed entire knowledgebase in LLM's context window without retrieval step. This is a baseline to compare against RAG approach.

# ============================================================

import pandas as pd
import chromadb
from chromadb.utils import embedding_functions
import ollama

file_path = "data/repository.xlsx"
df = pd.read_excel(file_path)
questions = df['Question'].astype(str).tolist()
answers   = df['Answer'].astype(str).tolist()
documents = [f"{q}\n{a}" for q, a in zip(questions, answers)]
text = "\n\n".join(documents)
print(len(text.split()))  # word count
print(len(text))  

print(f"Estimated tokens: {len(text) // 4}")  # rough estimate (4 chars per token   

demo_questions = [
        "Do you support single sign on?",
        "How does your system handle large numbers of users?",
        "What security certifications do you have?",
        "Can your system be deployed on-premises?",
        "Can your system be integrated with external systems?",
        "What is 2+2",
    ]

q =  "Do you support single sign on?"    
print(f"\nGenerating response with Ollama...")
for q in demo_questions:
    prompt = (
        f"Answer the question using ONLY the context below.\n"
        f"Do not add information not present in the context.\n\n"
        f"Context: {text}\n\n"
        f"Question: {q}\n\n"
        f"Answer:"
    )
    response = ollama.chat(
        model='llama3.1:8b',
        messages=[{'role': 'user', 'content': prompt}],
        options={'temperature': 0.0, 'num_ctx': 40000, 'num_gpu': 99}
    )
    print(f"Question: {q}")
    print(f"Answer: {response['message']['content']}")
    print("="*60)
    