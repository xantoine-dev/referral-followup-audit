WITH ranked_contacts AS (
    SELECT c.referral_id, CAST(c.contact_on AS DATE) AS contact_day,
           ROW_NUMBER() OVER (
               PARTITION BY c.referral_id ORDER BY c.contact_on, c.contact_id
           ) AS contact_order
    FROM contacts AS c
    JOIN referrals AS r USING (referral_id)
    WHERE c.disposition = 'reached'
      AND CAST(c.contact_on AS DATE) BETWEEN CAST(r.referred_on AS DATE) AND $cutoff
), cohort AS (
    SELECT r.referral_id, r.referred_on,
           CAST(c.contact_day AS VARCHAR) AS first_reached_on,
           date_diff('day', CAST(r.referred_on AS DATE), c.contact_day) AS days_to_contact,
           date_diff('day', CAST(r.referred_on AS DATE), $cutoff) AS observed_days
    FROM referrals AS r
    LEFT JOIN ranked_contacts AS c ON r.referral_id = c.referral_id AND c.contact_order = 1
)
SELECT referral_id, referred_on, first_reached_on, days_to_contact,
       observed_days >= $window_days AS eligible,
       CASE WHEN observed_days < 0 THEN 'after cutoff'
            WHEN observed_days < $window_days THEN 'window open'
            WHEN days_to_contact IS NULL THEN 'no contact'
            WHEN days_to_contact <= $window_days THEN 'on time'
            ELSE 'late' END AS outcome
FROM cohort
ORDER BY referral_id
