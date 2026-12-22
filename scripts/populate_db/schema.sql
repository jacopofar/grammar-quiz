PRAGMA foreign_keys = ON;

CREATE TABLE language (
    id       INTEGER PRIMARY KEY,
    iso693_3 TEXT    NOT NULL UNIQUE,
    name     TEXT
);

CREATE TABLE account (
    id INTEGER PRIMARY KEY AUTOINCREMENT
);

-- users logging in with credentials, not SSO
CREATE TABLE account_internal (
    id            INTEGER PRIMARY KEY REFERENCES account(id) ON DELETE CASCADE,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    password_salt TEXT    NOT NULL,
    creation      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- external / SSO identities, keyed by the provider's stable user id
CREATE TABLE account_identity (
    account_id   INTEGER NOT NULL REFERENCES account(id) ON DELETE CASCADE,
    provider     TEXT    NOT NULL,
    subject      TEXT    NOT NULL,
    email        TEXT,
    display_name TEXT,
    creation     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (provider, subject)
);

CREATE INDEX account_identity_account_id_index
    ON account_identity(account_id);

-- anonymous fake user, cannot login
INSERT INTO account (id) VALUES (1);
INSERT INTO account_internal (id, username, password_hash, password_salt)
VALUES (1, 'anonymous', 'fake', 'impossible hash');

CREATE TABLE card (
    from_lang    INTEGER NOT NULL REFERENCES language(id),
    to_lang      INTEGER NOT NULL REFERENCES language(id),
    from_id      INTEGER NOT NULL,
    to_id        INTEGER NOT NULL,
    from_txt     TEXT    NOT NULL,
    original_txt TEXT    NOT NULL,
    to_tokens    TEXT    NOT NULL,
    PRIMARY KEY (from_id, to_id)
);

CREATE INDEX card_from_lang_to_lang_index
    ON card(from_lang, to_lang);

CREATE TABLE card_user_state (
    from_id     INTEGER NOT NULL,
    to_id       INTEGER NOT NULL,
    account_id  INTEGER NOT NULL,
    next_review TEXT    NOT NULL,
    i_factor    INTEGER,
    ef_factor   REAL,
    FOREIGN KEY (from_id, to_id) REFERENCES card(from_id, to_id) ON DELETE CASCADE,
    PRIMARY KEY (from_id, to_id, account_id)
);

CREATE TABLE revlog (
    from_id          INTEGER NOT NULL,
    to_id            INTEGER NOT NULL,
    account_id       INTEGER NOT NULL,
    review_time      TEXT    NOT NULL,
    answers          TEXT    NOT NULL,
    expected_answers TEXT    NOT NULL,
    correct          INTEGER NOT NULL,
    FOREIGN KEY (from_id, to_id) REFERENCES card(from_id, to_id) ON DELETE CASCADE,
    PRIMARY KEY (from_id, to_id, account_id, review_time)
);

CREATE INDEX revlog_account_id_index ON revlog(account_id);

-- report of problem about cards
CREATE TABLE card_trouble (
    from_id     INTEGER NOT NULL,
    to_id       INTEGER NOT NULL,
    account_id  INTEGER NOT NULL,
    ts          TEXT    NOT NULL,
    description TEXT,
    issue_type  TEXT,
    FOREIGN KEY (from_id, to_id) REFERENCES card(from_id, to_id) ON DELETE CASCADE,
    PRIMARY KEY (from_id, to_id, account_id)
);

-- free-form custom notes about cards
CREATE TABLE card_note (
    from_id     INTEGER NOT NULL,
    to_id       INTEGER NOT NULL,
    account_id  INTEGER NOT NULL,
    ts          TEXT    NOT NULL,
    hint        TEXT,
    explanation TEXT,
    FOREIGN KEY (from_id, to_id) REFERENCES card(from_id, to_id) ON DELETE CASCADE,
    PRIMARY KEY (from_id, to_id, account_id)
);

-- latest used languages
CREATE TABLE latest_language (
    account_id INTEGER NOT NULL PRIMARY KEY,
    src_langs  TEXT    NOT NULL,
    tgt_lang   TEXT    NOT NULL
);
