INSERT INTO card_user_state (
    from_id,
    to_id,
    account_id,
    next_review,
    i_factor,
    ef_factor
    )
VALUES (
    :from_id,
    :to_id,
    :account_id,
    datetime('now', '+1 day'),
    1,
    2.3
    )
ON CONFLICT (from_id, to_id, account_id) DO UPDATE SET
    next_review = datetime('now', '+1 day'),
    i_factor = 1,
    ef_factor = MAX(1.3, card_user_state.ef_factor)
