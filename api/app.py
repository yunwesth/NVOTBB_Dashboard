from flask import Flask, request, jsonify, Response, stream_with_context
from flask_cors import CORS
import psycopg2
import psycopg2.extras
import os
import json
import pandas as pd
import io
from graph import run_graph

app = Flask(__name__)
CORS(app)

DB_URL = os.environ.get("DB_URL", "postgresql://baseball:baseball@baseball-db:5432/baseballdb")

def get_db():
    return psycopg2.connect(DB_URL)

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/api/upload", methods=["POST"])
def upload_csv():
    if "file" not in request.files:
        return jsonify({"error": "No file"}), 400

    file = request.files["file"]
    season = request.form.get("season", "2026")
    content = file.read().decode("utf-8-sig")
    df = pd.read_csv(io.StringIO(content), header=1)
    df = df[df["Last"].notna() & (df["Last"] != "") & (df["Number"] != "Totals")]

    conn = get_db()
    cur = conn.cursor()
    inserted = 0

    # Delete existing data for this season before inserting
    cur.execute("""
        DELETE FROM batting_stats WHERE season = %s;
        DELETE FROM pitching_stats WHERE season = %s;
        DELETE FROM fielding_stats WHERE season = %s;
    """, (season, season, season))
    cur.execute("""
        DELETE FROM players WHERE id NOT IN (
            SELECT player_id FROM batting_stats
            UNION SELECT player_id FROM pitching_stats
            UNION SELECT player_id FROM fielding_stats
        )
    """)

    for _, row in df.iterrows():
        try:
            number = int(row["Number"]) if str(row["Number"]).isdigit() else None
            cur.execute("""
                INSERT INTO players (number, last_name, first_name)
                VALUES (%s, %s, %s)
                ON CONFLICT DO NOTHING
                RETURNING id
            """, (number, str(row["Last"]), str(row["First"])))
            result = cur.fetchone()
            if result is None:
                cur.execute("SELECT id FROM players WHERE last_name=%s AND first_name=%s",
                            (str(row["Last"]), str(row["First"])))
                result = cur.fetchone()
            player_id = result[0]

            def safe_float(val, default=0):
                try:
                    return float(str(val).replace("-", "0") or 0)
                except:
                    return default

            def safe_int(val, default=0):
                try:
                    return int(float(str(val).replace("-", "0") or 0))
                except:
                    return default

            batting_extra = {
                "qab": safe_int(row.get("QAB")),
                "qab_pct": safe_float(row.get("QAB%")),
                "babip": safe_float(row.get("BABIP")),
                "ba_risp": safe_float(row.get("BA/RISP")),
                "ld_pct": safe_float(row.get("LD%")),
                "fb_pct": safe_float(row.get("FB%")),
                "gb_pct": safe_float(row.get("GB%")),
                "xbh": safe_int(row.get("XBH")),
                "tb": safe_int(row.get("TB")),
                "ps": safe_int(row.get("PS")),
                "ps_pa": safe_float(row.get("PS/PA")),
                "lob": safe_int(row.get("LOB")),
            }

            cur.execute("""
                INSERT INTO batting_stats
                (player_id, season, gp, pa, ab, avg, obp, slg, ops,
                 h, doubles, triples, hr, rbi, r, bb, so, hbp, sb, cs, sac, sf, extra_stats)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                player_id, season,
                safe_int(row.get("GP")), safe_int(row.get("PA")), safe_int(row.get("AB")),
                safe_float(row.get("AVG")), safe_float(row.get("OBP")),
                safe_float(row.get("SLG")), safe_float(row.get("OPS")),
                safe_int(row.get("H")), safe_int(row.get("2B")),
                safe_int(row.get("3B")), safe_int(row.get("HR")),
                safe_int(row.get("RBI")), safe_int(row.get("R")),
                safe_int(row.get("BB")), safe_int(row.get("SO")),
                safe_int(row.get("HBP")), safe_int(row.get("SB")),
                safe_int(row.get("CS")), safe_int(row.get("SAC")),
                safe_int(row.get("SF")), json.dumps(batting_extra)
            ))

            pitching_extra = {
                "fip": safe_float(row.get("FIP")),
                "s_pct": safe_float(row.get("S%")),
                "fps_pct": safe_float(row.get("FPS%")),
                "k_bf": safe_float(row.get("K/BF")),
                "k_bb": safe_float(row.get("K/BB")),
                "p_ip": safe_float(row.get("P/IP")),
                "go_ao": safe_float(row.get("GO/AO")),
                "lob": safe_int(row.get("LOB.1") if "LOB.1" in row else row.get("LOB")),
            }

            cur.execute("""
                INSERT INTO pitching_stats
                (player_id, season, ip, gp, gs, bf, w, l, sv,
                 era, whip, h_allowed, r_allowed, er, bb, so, hbp, wp, baa, extra_stats)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                player_id, season,
                safe_float(row.get("IP")), safe_int(row.get("GP.1") if "GP.1" in row else 0),
                safe_int(row.get("GS")), safe_int(row.get("BF")),
                safe_int(row.get("W")), safe_int(row.get("L")), safe_int(row.get("SV")),
                safe_float(row.get("ERA")), safe_float(row.get("WHIP")),
                safe_int(row.get("H.1") if "H.1" in row else 0),
                safe_int(row.get("R.1") if "R.1" in row else 0),
                safe_int(row.get("ER")), safe_int(row.get("BB.1") if "BB.1" in row else 0),
                safe_int(row.get("SO.1") if "SO.1" in row else 0),
                safe_int(row.get("HBP.1") if "HBP.1" in row else 0),
                safe_int(row.get("WP")), safe_float(row.get("BAA")),
                json.dumps(pitching_extra)
            ))

            fielding_extra = {
                "inn_by_pos": {
                    "P": safe_float(row.get("P")),
                    "C": safe_float(row.get("C")),
                    "1B": safe_float(row.get("1B.1") if "1B.1" in row else row.get("1B")),
                    "2B": safe_float(row.get("2B.1") if "2B.1" in row else row.get("2B")),
                    "3B": safe_float(row.get("3B.1") if "3B.1" in row else row.get("3B")),
                    "SS": safe_float(row.get("SS")),
                    "LF": safe_float(row.get("LF")),
                    "CF": safe_float(row.get("CF")),
                    "RF": safe_float(row.get("RF")),
                }
            }

            cur.execute("""
                INSERT INTO fielding_stats
                (player_id, season, tc, po, a, e, fpct, dp, inn, extra_stats)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                player_id, season,
                safe_int(row.get("TC")), safe_int(row.get("PO")),
                safe_int(row.get("A")), safe_int(row.get("E")),
                safe_float(row.get("FPCT")), safe_int(row.get("DP")),
                safe_float(row.get("Total")), json.dumps(fielding_extra)
            ))

            inserted += 1
        except Exception as e:
            print(f"Error on row {row.get('Last')}: {e}")
            continue

    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"inserted": inserted})

@app.route("/api/players")
def get_players():
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("""
        SELECT p.id, p.number, p.last_name, p.first_name,
               b.gp, b.pa, b.ab, b.avg, b.obp, b.slg, b.ops,
               b.h, b.doubles, b.triples, b.hr, b.rbi, b.r,
               b.bb, b.so, b.sb, b.hbp,
               pi.ip, pi.era, pi.whip, pi.w, pi.l, pi.sv,
               pi.so as p_so, pi.bb as p_bb
        FROM players p
        LEFT JOIN batting_stats b ON b.player_id = p.id
        LEFT JOIN pitching_stats pi ON pi.player_id = p.id
        ORDER BY p.number
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route("/api/players/<int:player_id>")
def get_player(player_id):
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM players WHERE id=%s", (player_id,))
    player = dict(cur.fetchone())
    cur.execute("SELECT * FROM batting_stats WHERE player_id=%s", (player_id,))
    player["batting"] = [dict(r) for r in cur.fetchall()]
    cur.execute("SELECT * FROM pitching_stats WHERE player_id=%s", (player_id,))
    player["pitching"] = [dict(r) for r in cur.fetchall()]
    cur.execute("SELECT * FROM fielding_stats WHERE player_id=%s", (player_id,))
    player["fielding"] = [dict(r) for r in cur.fetchall()]
    cur.close()
    conn.close()
    return jsonify(player)

@app.route("/api/lineups", methods=["GET"])
def get_lineups():
    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute("SELECT * FROM lineups ORDER BY created_at DESC")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route("/api/lineups", methods=["POST"])
def save_lineup():
    data = request.json
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO lineups (name, lineup_data, notes)
        VALUES (%s, %s, %s) RETURNING id
    """, (data.get("name"), json.dumps(data.get("lineup")), data.get("notes", "")))
    lineup_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"id": lineup_id})

@app.route("/api/ask")
def ask():
    question = request.args.get("q", "")
    if not question:
        return jsonify({"error": "No question"}), 400

    def generate():
        for chunk in run_graph(question):
            yield f"data: {json.dumps({'chunk': chunk})}\n\n"
        yield "data: [DONE]\n\n"

    return Response(stream_with_context(generate()),
                    mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=4001, debug=True)

@app.route("/api/lineup/simulate", methods=["POST"])
def simulate_lineup():
    data = request.json
    lineup = data.get("lineup", [])
    if len(lineup) != 9:
        return jsonify({"error": "Need exactly 9 players"}), 400

    conn = get_db()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    results = []
    for slot in lineup:
        player_id = slot.get("player_id")
        cur.execute("""
            SELECT p.first_name, p.last_name, p.number,
                   b.ab, b.h, b.doubles, b.triples, b.hr,
                   b.bb, b.hbp, b.sf, b.sb, b.so,
                   b.avg, b.obp, b.slg, b.ops, b.pa
            FROM players p
            LEFT JOIN batting_stats b ON b.player_id = p.id
            WHERE p.id = %s
        """, (player_id,))
        row = cur.fetchone()
        if row:
            results.append(dict(row))

    cur.close()
    conn.close()

    # wOBA weights (2024 MLB standard)
    wBB   = 0.690
    wHBP  = 0.720
    w1B   = 0.890
    w2B   = 1.270
    w3B   = 1.620
    wHR   = 2.100
    wOBA_scale = 1.15
    lg_wOBA = 0.320
    lg_R_PA = 0.120  # league avg runs per PA

    # Batting order PA weight (1st batter gets most PAs)
    # Over 162 games: slot 1 ~720 PA, slot 9 ~640 PA
    # Normalize to per-game (9 innings)
    pa_weights = [4.85, 4.75, 4.70, 4.65, 4.60, 4.55, 4.50, 4.45, 4.40]

    player_stats = []
    total_expected_runs = 0

    for i, row in enumerate(results):
        ab   = row.get('ab') or 0
        h    = row.get('h') or 0
        d    = row.get('doubles') or 0
        t    = row.get('triples') or 0
        hr   = row.get('hr') or 0
        bb   = row.get('bb') or 0
        hbp  = row.get('hbp') or 0
        sf   = row.get('sf') or 0

        singles = h - d - t - hr
        denom = ab + bb + hbp + sf
        if denom > 0:
            woba = (wBB*bb + wHBP*hbp + w1B*singles + w2B*d + w3B*t + wHR*hr) / denom
        else:
            woba = lg_wOBA

        # wRAA per PA
        wraa_per_pa = (woba - lg_wOBA) / wOBA_scale

        # Expected runs contribution this slot
        pa_this_slot = pa_weights[i]
        expected_runs = (lg_R_PA + wraa_per_pa) * pa_this_slot

        player_stats.append({
            "order": i + 1,
            "name": f"{row['first_name']} {row['last_name']}",
            "number": row['number'],
            "woba": round(woba, 3),
            "wraa_per_pa": round(wraa_per_pa, 3),
            "expected_runs": round(expected_runs, 3),
            "avg": row.get('avg') or 0,
            "obp": row.get('obp') or 0,
            "ops": row.get('ops') or 0,
        })
        total_expected_runs += expected_runs

    return jsonify({
        "expected_runs": round(total_expected_runs, 3),
        "players": player_stats
    })
