INSERT INTO revlog (
              from_id,
              to_id,
              account_id,
              review_time,
              answers,
              expected_answers,
              correct
              )
VALUES (
    :from_id,
    :to_id,
    :account_id,
    :review_time,
    :answers,
    :expected_answers,
    :correct
)
