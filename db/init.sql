CREATE TABLE IF NOT EXISTS players (
    id SERIAL PRIMARY KEY,
    number INTEGER,
    last_name VARCHAR(100),
    first_name VARCHAR(100),
    position VARCHAR(20),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS batting_stats (
    id SERIAL PRIMARY KEY,
    player_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
    season VARCHAR(20) DEFAULT '2026',
    gp INTEGER DEFAULT 0,
    pa INTEGER DEFAULT 0,
    ab INTEGER DEFAULT 0,
    avg NUMERIC(5,3) DEFAULT 0,
    obp NUMERIC(5,3) DEFAULT 0,
    slg NUMERIC(5,3) DEFAULT 0,
    ops NUMERIC(5,3) DEFAULT 0,
    h INTEGER DEFAULT 0,
    doubles INTEGER DEFAULT 0,
    triples INTEGER DEFAULT 0,
    hr INTEGER DEFAULT 0,
    rbi INTEGER DEFAULT 0,
    r INTEGER DEFAULT 0,
    bb INTEGER DEFAULT 0,
    so INTEGER DEFAULT 0,
    hbp INTEGER DEFAULT 0,
    sb INTEGER DEFAULT 0,
    cs INTEGER DEFAULT 0,
    sac INTEGER DEFAULT 0,
    sf INTEGER DEFAULT 0,
    extra_stats JSONB,
    uploaded_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pitching_stats (
    id SERIAL PRIMARY KEY,
    player_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
    season VARCHAR(20) DEFAULT '2026',
    ip NUMERIC(5,1) DEFAULT 0,
    gp INTEGER DEFAULT 0,
    gs INTEGER DEFAULT 0,
    bf INTEGER DEFAULT 0,
    w INTEGER DEFAULT 0,
    l INTEGER DEFAULT 0,
    sv INTEGER DEFAULT 0,
    era NUMERIC(5,2) DEFAULT 0,
    whip NUMERIC(5,3) DEFAULT 0,
    h_allowed INTEGER DEFAULT 0,
    r_allowed INTEGER DEFAULT 0,
    er INTEGER DEFAULT 0,
    bb INTEGER DEFAULT 0,
    so INTEGER DEFAULT 0,
    hbp INTEGER DEFAULT 0,
    wp INTEGER DEFAULT 0,
    baa NUMERIC(5,3) DEFAULT 0,
    extra_stats JSONB,
    uploaded_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS fielding_stats (
    id SERIAL PRIMARY KEY,
    player_id INTEGER REFERENCES players(id) ON DELETE CASCADE,
    season VARCHAR(20) DEFAULT '2026',
    tc INTEGER DEFAULT 0,
    po INTEGER DEFAULT 0,
    a INTEGER DEFAULT 0,
    e INTEGER DEFAULT 0,
    fpct NUMERIC(5,3) DEFAULT 0,
    dp INTEGER DEFAULT 0,
    inn NUMERIC(5,1) DEFAULT 0,
    extra_stats JSONB,
    uploaded_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS lineups (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    lineup_data JSONB,
    notes TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS game_log (
    id SERIAL PRIMARY KEY,
    game_date DATE,
    opponent VARCHAR(100),
    home_away VARCHAR(10),
    our_score INTEGER,
    opp_score INTEGER,
    result VARCHAR(5),
    notes TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_batting_player ON batting_stats(player_id);
CREATE INDEX IF NOT EXISTS idx_pitching_player ON pitching_stats(player_id);
CREATE INDEX IF NOT EXISTS idx_fielding_player ON fielding_stats(player_id);
