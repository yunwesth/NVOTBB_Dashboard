import psycopg2
import psycopg2.extras
import requests
import os
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://10.78.10.93:11434")
QDRANT_URL = os.environ.get("QDRANT_URL", "http://baseball-qdrant:6333")
DB_URL = os.environ.get("DB_URL", "postgresql://baseball:baseball@baseball-db:5432/baseballdb")
COLLECTION = "baseball_players"

def get_embedding(text: str) -> list:
    res = requests.post(f"{OLLAMA_URL}/api/embeddings", json={
        "model": "nomic-embed-text",
        "prompt": text
    })
    return res.json()["embedding"]

def player_to_text(row: dict) -> str:
    text = f"선수: #{row['number']} {row['first_name']} {row['last_name']}\n"
    text += f"타격: 타율={row['avg']} 출루율={row['obp']} OPS={row['ops']} "
    text += f"안타={row['h']} 홈런={row['hr']} 타점={row['rbi']} "
    text += f"볼넷={row['bb']} 삼진={row['so']} 도루={row['sb']}\n"
    if row.get('ip') and float(row['ip']) > 0:
        text += f"투구: 이닝={row['ip']} ERA={row['era']} WHIP={row['whip']} "
        text += f"{row['w']}승 {row['l']}패 세이브={row['sv']} 삼진={row['p_so']}\n"
    return text

def run():
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("""
        SELECT p.id, p.number, p.first_name, p.last_name,
               b.avg, b.obp, b.slg, b.ops,
               b.h, b.ab, b.hr, b.rbi, b.r,
               b.bb, b.so, b.sb, b.hbp,
               b.doubles, b.triples,
               pi.ip, pi.era, pi.whip,
               pi.w, pi.l, pi.sv,
               pi.so as p_so, pi.bb as p_bb, pi.baa
        FROM players p
        LEFT JOIN batting_stats b ON b.player_id = p.id
        LEFT JOIN pitching_stats pi ON pi.player_id = p.id
    """)
    players = cur.fetchall()
    cur.close()
    conn.close()

    client = QdrantClient(url=QDRANT_URL)

    try:
        client.get_collection(COLLECTION)
        client.delete_collection(COLLECTION)
    except:
        pass

    sample_embedding = get_embedding("test")
    vector_size = len(sample_embedding)

    client.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE)
    )

    points = []
    for i, row in enumerate(players):
        row = dict(row)
        text = player_to_text(row)
        embedding = get_embedding(text)
        points.append(PointStruct(
            id=i,
            vector=embedding,
            payload={"text": text, "player_id": row["id"],
                     "name": f"{row['first_name']} {row['last_name']}",
                     "number": row["number"]}
        ))
        print(f"Vectorized: #{row['number']} {row['last_name']}")

    client.upsert(collection_name=COLLECTION, points=points)
    print(f"Done. {len(points)} players vectorized.")

if __name__ == "__main__":
    run()
