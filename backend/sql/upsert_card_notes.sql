INSERT INTO card_note (
      from_id,
      to_id,
      account_id,
      ts,
      hint,
      explanation
)
VALUES (
    :from_id,
    :to_id,
    :account_id,
    CURRENT_TIMESTAMP,
    :hint,
    :explanation
)
ON CONFLICT (from_id, to_id, account_id) DO UPDATE SET
    hint = excluded.hint,
    explanation = excluded.explanation,
    ts = CURRENT_TIMESTAMP
