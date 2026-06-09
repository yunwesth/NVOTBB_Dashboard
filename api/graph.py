from langgraph.graph import StateGraph, END
from qdrant_client import QdrantClient
import requests
import os
import psycopg2
import psycopg2.extras
import json
from typing import TypedDict, Generator

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://10.78.10.93:11434")
QDRANT_URL = os.environ.get("QDRANT_URL", "http://baseball-qdrant:6333")
DB_URL = os.environ.get("DB_URL", "postgresql://baseball:baseball@baseball-db:5432/baseballdb")
COLLECTION = "baseball_players"

class GraphState(TypedDict):
    question: str
    context: str
    answer: str

def get_embedding(text: str) -> list:
    res = requests.post(f"{OLLAMA_URL}/api/embeddings", json={
        "model": "nomic-embed-text",
        "prompt": text
    })
    return res.json()["embedding"]

def retrieve(state: GraphState) -> GraphState:
    question = state["question"]
    try:
        client = QdrantClient(url=QDRANT_URL)
        embedding = get_embedding(question)
        results = client.search(
            collection_name=COLLECTION,
            query_vector=embedding,
            limit=5
        )
        context_parts = [r.payload.get("text", "") for r in results]
        context = "\n\n".join(context_parts)
    except Exception as e:
        print(f"Qdrant retrieve error: {e}")
        conn = psycopg2.connect(DB_URL)
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("""
            SELECT p.first_name, p.last_name, p.number,
                   b.avg, b.obp, b.ops, b.hr, b.rbi, b.sb,
                   b.h, b.ab, b.bb, b.so,
                   pi.ip, pi.era, pi.whip, pi.w, pi.l
            FROM players p
            LEFT JOIN batting_stats b ON b.player_id = p.id
            LEFT JOIN pitching_stats pi ON pi.player_id = p.id
        """)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        context = "\n".join([
            f"#{r['number']} {r['first_name']} {r['last_name']}: "
            f"AVG={r['avg']} OBP={r['obp']} OPS={r['ops']} "
            f"HR={r['hr']} RBI={r['rbi']} SB={r['sb']} "
            f"IP={r['ip']} ERA={r['era']} WHIP={r['whip']}"
            for r in rows
        ])

    return {**state, "context": context}

def generate(state: GraphState) -> GraphState:
    return {**state, "answer": ""}

def build_graph():
    g = StateGraph(GraphState)
    g.add_node("retrieve", retrieve)
    g.add_node("generate", generate)
    g.set_entry_point("retrieve")
    g.add_edge("retrieve", "generate")
    g.add_edge("generate", END)
    return g.compile()

graph = build_graph()

def run_graph(question: str) -> Generator[str, None, None]:
    state = graph.invoke({"question": question, "context": "", "answer": ""})
    context = state["context"]

    prompt = f"""You are a baseball analyst assistant for a high school baseball team.
Use the following player stats to answer the question accurately and concisely.
Always respond in English only.
Be direct and specific — reference player names and numbers in your answers.

Player Data:
{context}

Question: {question}

Answer:"""

    res = requests.post(f"{OLLAMA_URL}/api/generate", json={
        "model": "qwen2.5:14b-instruct-q4_K_M",
        "prompt": prompt,
        "stream": True
    }, stream=True)

    for line in res.iter_lines():
        if line:
            try:
                data = json.loads(line.decode("utf-8"))
                if "response" in data:
                    yield data["response"]
                if data.get("done"):
                    break
            except:
                continue
