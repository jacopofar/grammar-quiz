-- retrieves up to :limit cards never seen by a given user and source/target language
SELECT
    fl.name        AS from_language,
    tl.name        AS to_language,
    fl.iso693_3    AS from_language_code,
    tl.iso693_3    AS to_language_code,
    c.from_id      AS from_id,
    c.to_id        AS to_id,
    c.from_txt     AS from_text,
    c.to_tokens    AS to_tokens,
    c.original_txt AS to_text
FROM
    card c
        JOIN language fl
              ON fl.id = c.from_lang
        JOIN language tl
              ON tl.id = c.to_lang
        LEFT JOIN card_user_state cus
                  ON c.from_id = cus.from_id
                      AND c.to_id = cus.to_id
                      AND cus.account_id = :account_id
        LEFT JOIN card_trouble tro
                  ON c.from_id = tro.from_id
                      AND c.to_id = tro.to_id
                      AND tro.account_id = :account_id
WHERE
      fl.iso693_3 IN (SELECT value FROM json_each(:source_langs))
  AND tl.iso693_3 = :target_lang
  AND cus.account_id IS NULL
  AND tro.account_id IS NULL
  AND (
      :filter_cefr = 0
      OR fl.iso693_3 <> 'eng'
      OR c.from_cefr IN (SELECT value FROM json_each(:cefr_levels))
  )
ORDER BY
    c.from_id,
    c.to_id
LIMIT :limit
