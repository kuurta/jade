import sqlite3
import math


DATABASE = "jade_memory.db"


# ============================================================
# DATABASE SETUP
# ============================================================

def setup_database():

    connection = sqlite3.connect(DATABASE)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            memory TEXT NOT NULL
        )
    """)

    # Check which columns already exist
    columns = connection.execute(
        "PRAGMA table_info(memories)"
    ).fetchall()

    column_names = [
        column[1]
        for column in columns
    ]

    # Add embedding column if it doesn't exist
    if "embedding" not in column_names:

        connection.execute(
            """
            ALTER TABLE memories
            ADD COLUMN embedding TEXT
            """
        )

    connection.commit()
    connection.close()


# ============================================================
# SAVE MEMORY
# ============================================================

def save_memory(memory, embedding=None):

    connection = sqlite3.connect(DATABASE)

    embedding_text = None

    if embedding is not None:

        embedding_text = ",".join(
            str(value)
            for value in embedding
        )

    connection.execute(
        """
        INSERT INTO memories (memory, embedding)
        VALUES (?, ?)
        """,
        (
            memory,
            embedding_text
        )
    )

    connection.commit()
    connection.close()


# ============================================================
# GET ALL MEMORIES
# ============================================================

def get_memories():

    connection = sqlite3.connect(DATABASE)

    cursor = connection.execute(
        """
        SELECT memory
        FROM memories
        ORDER BY id
        """
    )

    memories = [
        row[0]
        for row in cursor.fetchall()
    ]

    connection.close()

    return memories


# ============================================================
# GET MEMORIES WITH EMBEDDINGS
# ============================================================

def get_memories_with_embeddings():

    connection = sqlite3.connect(DATABASE)

    cursor = connection.execute(
        """
        SELECT id, memory, embedding
        FROM memories
        WHERE embedding IS NOT NULL
        ORDER BY id
        """
    )

    memories = cursor.fetchall()

    connection.close()

    return memories


# ============================================================
# KEYWORD SEARCH
# ============================================================

def search_memory(query):

    connection = sqlite3.connect(DATABASE)

    cursor = connection.execute(
        """
        SELECT memory
        FROM memories
        WHERE memory LIKE ?
        ORDER BY id DESC
        """,
        (
            f"%{query}%",
        )
    )

    memories = [
        row[0]
        for row in cursor.fetchall()
    ]

    connection.close()

    return memories


# ============================================================
# COSINE SIMILARITY
# ============================================================

def cosine_similarity(vector_a, vector_b):

    if not vector_a or not vector_b:
        return 0

    dot_product = sum(
        a * b
        for a, b in zip(vector_a, vector_b)
    )

    magnitude_a = math.sqrt(
        sum(
            a * a
            for a in vector_a
        )
    )

    magnitude_b = math.sqrt(
        sum(
            b * b
            for b in vector_b
        )
    )

    if magnitude_a == 0 or magnitude_b == 0:
        return 0

    return (
        dot_product
        / (magnitude_a * magnitude_b)
    )


# ============================================================
# SEMANTIC MEMORY SEARCH
# ============================================================

def semantic_search(query_embedding, limit=5):

    memories = get_memories_with_embeddings()

    results = []

    for memory_id, memory, embedding_text in memories:

        stored_embedding = [
            float(value)
            for value in embedding_text.split(",")
        ]

        similarity = cosine_similarity(
            query_embedding,
            stored_embedding
        )

        results.append(
            (
                similarity,
                memory
            )
        )

    results.sort(
        key=lambda item: item[0],
        reverse=True
    )

    return [
        memory
        for similarity, memory
        in results[:limit]
    ]