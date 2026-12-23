ALTER TABLE card ADD COLUMN from_cefr TEXT;

DROP INDEX IF EXISTS card_from_lang_to_lang_index;
CREATE INDEX card_from_lang_to_lang_index
    ON card(from_lang, to_lang, from_cefr);
