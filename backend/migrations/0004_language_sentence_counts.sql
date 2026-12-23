CREATE TABLE language_sentence_count (
    language_id    INTEGER PRIMARY KEY REFERENCES language(id) ON DELETE CASCADE,
    sentence_count INTEGER NOT NULL
);

INSERT INTO language_sentence_count (language_id, sentence_count)
SELECT lang_id, COUNT(*)
FROM (
    SELECT from_lang AS lang_id, from_id AS sentence_id FROM card
    UNION
    SELECT to_lang AS lang_id, to_id AS sentence_id FROM card
)
GROUP BY lang_id;
