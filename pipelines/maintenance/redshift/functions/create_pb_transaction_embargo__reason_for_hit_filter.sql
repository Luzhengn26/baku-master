CREATE OR REPLACE FUNCTION pb_transaction_embargo__reason_for_hit_filter (VARCHAR)
RETURNS VARCHAR
STABLE
AS $$
    SELECT
        CASE
            WHEN $1 IS NULL THEN NULL
            WHEN TRIM(SPLIT_PART($1, '-', 1)) IN (
              'BannedBic',
              'BannedIbanHit',
              'CountryWatchList',
              'First Name Hit',
              'FTRIncomingPayerAddr',
              'FTRIncomingPayerAddress',
              'IncomingAmountTooBig',
              'Info4C',
              'Info4CExtended',
              'Last Name Hit',
              'Length Match Reject',
              'MacauHit',
              'Malformed Request',
              'OutgoingAmountTooBig',
              'OutgoingToBannedBank',
              'PotentialTakeoverAtt',
              'PotentialTakeoverAttempt',
              'ReferenceTextHit',
              'Unique Character Mat',
              'Unique Character Match Reject'
          )
        THEN LEFT(TRIM(SPLIT_PART($1, '-', 1)), 20)
        ELSE 'Unknown'
    END
$$ LANGUAGE SQL;

GRANT EXECUTE ON FUNCTION pb_transaction_embargo__reason_for_hit_filter(VARCHAR) TO PUBLIC;
