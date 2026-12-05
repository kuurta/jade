from pathlib import Path
from sentence_transformers import SentenceTransformer, util

KNOWLEDGE_FOLDER = Path("knowledge")

# Load the embedding model once when Jade starts
model = SentenceTransformer("all-MiniLM-L6-v2")

documents = []
document_embeddings = None


def load_documents():
    global documents, document_embeddings

    documents = []

    for file in KNOWLEDGE_FOLDER.glob("*.txt"):
        text = file.read_text(encoding="utf-8").strip()

        if not text:
            continue

        # Split large documents into smaller chunks
        words = text.split()
        chunk_size = 150

        for i in range(0, len(words), chunk_size):
            chunk = " ".join(words[i:i + chunk_size])

            documents.append({
                "filename": file.name,
                "text": chunk
            })

    # Create embeddings only once
    if documents:
        texts = [document["text"] for document in documents]

        document_embeddings = model.encode(
            texts,
            convert_to_tensor=True
        )


def search_knowledge(question):
    if not documents or document_embeddings is None:
        return None

    question_embedding = model.encode(
        question,
        convert_to_tensor=True
    )

    similarities = util.cos_sim(
        question_embedding,
        document_embeddings
    )[0]

    best_index = similarities.argmax().item()
    best_score = similarities[best_index].item()

    return documents[best_index], best_score


# Load the knowledge base once when this module starts
load_documents()