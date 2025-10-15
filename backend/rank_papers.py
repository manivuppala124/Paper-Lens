# from sentence_transformers import SentenceTransformer
# from sklearn.metrics.pairwise import cosine_similarity

# # Load the sentence embedding model
# model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

# def rank_papers(query, papers, top_k=5):
#     """
#     Ranks research papers based on semantic similarity to the query.
#     """
#     # Compute query embedding
#     query_embedding = model.encode([query])

#     # Compute embeddings for paper abstracts
#     paper_embeddings = model.encode([paper["abstract"] or "" for paper in papers])

#     # Compute cosine similarity
#     similarities = cosine_similarity(query_embedding, paper_embeddings)[0]

#     # Attach similarity scores to papers
#     for i, paper in enumerate(papers):
#         paper["score"] = float(similarities[i])  # Convert numpy.float32 to Python float

#     # Sort papers by similarity score
#     ranked_papers = sorted(papers, key=lambda x: x["score"], reverse=True)

#     # Return top K papers
#     return ranked_papers[:top_k]


from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
import re

# Load a more advanced sentence embedding model
model = SentenceTransformer("sentence-transformers/all-mpnet-base-v2")

def clean_text(text):
    """
    Cleans the text by removing citations and special characters.
    """
    return re.sub(r"\[.*?\]", "", text)

def rank_papers(query, papers, top_k=5):
    """
    Ranks research papers based on semantic similarity to the query.
    """
    # Clean the query and abstracts
    query = clean_text(query)
    for paper in papers:
        paper["abstract"] = clean_text(paper["abstract"] or "")

    # Compute query embedding
    query_embedding = model.encode([query])

    # Compute embeddings for paper abstracts
    paper_embeddings = model.encode([paper["abstract"] for paper in papers])

    # Compute cosine similarity
    similarities = cosine_similarity(query_embedding, paper_embeddings)[0]

    # Attach similarity scores to papers
    for i, paper in enumerate(papers):
        recency_weight = 1 + (2025 - paper["year"]) * 0.01  # Boost recent papers
        keyword_match = sum(1 for word in query.split() if word.lower() in paper["abstract"].lower())
        paper["score"] = float(similarities[i]) * recency_weight + keyword_match * 0.1

    # Sort papers by similarity score
    ranked_papers = sorted(papers, key=lambda x: x["score"], reverse=True)

    # Normalize scores
    max_score = max(paper["score"] for paper in ranked_papers)
    for paper in ranked_papers:
        paper["score"] = paper["score"] / max_score

    # Return top K papers
    return ranked_papers[:top_k]