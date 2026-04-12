

def ensure_faiss_index():
    from langchain_community.vectorstores import FAISS
    from langchain_huggingface import HuggingFaceEmbeddings
    import os

    embeddings = HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )

    if not os.path.exists("faiss_index"):
        print("[INFO] Creating FAISS...")

        with open("data.txt", "r", encoding="utf-8") as f:
            texts = [t.strip() for t in f.readlines() if t.strip()]

        db = FAISS.from_texts(texts, embeddings)
        db.save_local("faiss_index")

    else:
        print("[INFO] FAISS already exists")
        db = FAISS.load_local(
            "faiss_index",
            embeddings,
            allow_dangerous_deserialization=True
        )

    return db   # ✅ THIS LINE MUST EXIST