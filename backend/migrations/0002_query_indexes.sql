-- Indexes for study draws, revision stats, and review exports.
CREATE INDEX card_user_state_account_next_review_index
    ON card_user_state(account_id, next_review);

DROP INDEX IF EXISTS revlog_account_id_index;
CREATE INDEX revlog_account_review_time_index
    ON revlog(account_id, review_time, correct);
