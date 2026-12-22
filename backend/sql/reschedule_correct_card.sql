INSERT INTO card_user_state (
    from_id,
    to_id,
    account_id,
    next_review,
    i_factor,
    ef_factor
    )
VALUES(
    :from_id,
    :to_id,
    :account_id,
    datetime('now', '+1 day'),
    1,
    2.65
 )
ON CONFLICT (from_id, to_id, account_id)
DO UPDATE SET
    next_review = datetime(
        'now',
        '+' || CAST(ROUND(card_user_state.i_factor) AS INTEGER) || ' days'
    ),
    i_factor = CASE
        WHEN card_user_state.i_factor = 1
            THEN 6
        ELSE CAST(ROUND(card_user_state.i_factor * card_user_state.ef_factor) AS INTEGER)
    END,
    ef_factor = MAX(1.3, card_user_state.ef_factor + 0.15)
