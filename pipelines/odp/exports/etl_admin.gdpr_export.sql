-- FUNCTION: etl_admin.gdpr_export(text)

CREATE OR REPLACE FUNCTION etl_admin.gdpr_export(user_id text) RETURNS jsonb
LANGUAGE plpgsql
AS
$$
DECLARE
    -- vars to collect data
    account_data jsonb;
    bank_transfers_data jsonb;
    card_transactions_data jsonb;
    transferwise_data jsonb;
    moneybeam_data jsonb;
    cash26_data jsonb;
    savings_data jsonb;
    credit_data jsonb;
    invest_data jsonb;
    invest_balances_data jsonb;
    referrals_data jsonb;
    premium_card_data jsonb;
    internal_fee_data jsonb;
    insurance_data jsonb;
    overdraft_data jsonb;
    spaces_data jsonb;
    spaces_transaction_data jsonb;
    rules_data jsonb;
    crypto_data jsonb;
    payload jsonb;

    transaction_info text;
    query TEXT;

    -- vars to profile data calculation
    account_data_time numeric(16, 8);
    bank_transfers_data_time numeric(16, 8);
    card_transactions_data_time numeric(16, 8);
    transferwise_data_time numeric(16, 8);
    moneybeam_data_time numeric(16, 8);
    cash26_data_time numeric(16, 8);
    savings_data_time numeric(16, 8);
    credit_data_time numeric(16, 8);
    invest_data_time numeric(16, 8);
    invest_balances_data_time numeric(16, 8);
    referrals_data_time numeric(16, 8);
    premium_card_data_time numeric(16, 8);
    internal_fee_data_time numeric(16, 8);
    insurance_data_time numeric(16, 8);
    overdraft_data_time numeric(16, 8);
    spaces_data_time numeric(16, 8);
    spaces_transaction_data_time numeric(16, 8);
    rules_data_time numeric(16, 8);
    crypto_data_time numeric(16, 8);

    -- var to profile e2e calculation
    routine_start timestamp;
    routine_end timestamp;
    -- reusable var to collect calculation interval
    start_time timestamp;
    end_time timestamp;
BEGIN
    transaction_info := 'temp_table_' || REPLACE(uuid_generate_v4()::TEXT, '-', '');
    -- RAISE NOTICE 'temp_table_name = %s', transaction_info;
    EXECUTE
    'CREATE TEMPORARY TABLE ' || quote_ident(transaction_info) || ' AS
    WITH cte AS (
        SELECT
            t.id,
            c.value AS category,
            t.note,
            COALESCE(ARRAY_AGG(tag), NULL) as tags
        FROM zincum_public.transaction_info AS t
        INNER JOIN (
            SELECT
                id,
                MAX(updated) AS max_ts
            FROM zincum_public.transaction_info
            WHERE initiator_user_id = ''' || $1 || '''            GROUP BY id
        ) AS latest
            ON latest.id = t.id
            AND latest.max_ts = t.updated
            AND t.initiator_user_id = ''' || $1 || '''        INNER JOIN zincum_public.category_info as c
            ON c.id = t.category
        LEFT JOIN zincum_public.tag as tag_info
            ON tag_info.transaction_id = t.id
            AND tag_info.user_id = ''' || $1 || '''        WHERE t.is_visible is True
        GROUP BY 1, 2, 3
    )
    SELECT *
    FROM cte';

    routine_start = clock_timestamp();
    RAISE NOTICE 'getting account_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        SELECT to_jsonb(array_agg(account_data)) AS account_data
        FROM (
            SELECT
                concat(first_name, ' ', last_name) AS name,
                nationality,
                gender,
                birth_date,
                street,
                house_number_block,
                address_line1,
                address_line2,
                zip_code,
                city,
                country,
                phone_number,
                email,
                occupation,
                industry
            FROM cmd_private.users uss
            INNER JOIN cmd_private.address addr
                ON uss.id = addr.user_id
            LEFT JOIN cmd_public.user_occupation occ
                ON uss.id = occ.user_id
            WHERE 1=1
                AND addr."type"='SHIPPING'
                AND uss.id = $1
        ) account_data;
        $SQL$
    INTO account_data USING user_id;
    end_time = clock_timestamp();
    account_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting bank_transfers_data';
    start_time = clock_timestamp();
    query :=
        $SQL$        SELECT to_jsonb(array_agg(bank_transfers_data)) AS bank_transfers_data
        FROM (
            SELECT
                zt."type",
                zt.bank_balance_impact AS amount,
                zt.user_certified_ts AS ts,
                COALESCE(zt.reference_text, '') AS reference_text,
                c.category AS category,
                c.note,
                c.tags
            FROM cmd_public.users u
            INNER JOIN (
                SELECT
                    zt.id,
                    zt."type",
                    zt.bank_balance_impact,
                    zt.user_certified_ts,
                    zt.reference_text,
                    ua.user_id
                FROM zirconium_private.transaction zt
                INNER JOIN carbonium_public.user_account AS ua
                    ON zt.account_id = ua.account_id
                    AND zt.type in ('CT', 'DD', 'DR', 'DT')
                    AND zt.payment_scheme != 'SPACES'
                INNER JOIN carbonium_public.account_comp AS a
                    ON ua.account_id = a.id
                LEFT JOIN carbonium_public.preferred_account pa
                    ON a.id = pa.account_id
                WHERE (
                    (a.role = 'PRIMARY')
                    OR (a.role = 'IGNORED'
                        AND a.type = 'CURRENT'
                        AND (a.is_internal = TRUE OR pa.account_id IS NOT NULL))
                )
            ) AS zt
                ON u.id = zt.user_id
            LEFT JOIN %I AS c
                ON c.id = zt.id
            WHERE u.id = $1
                AND zt.user_certified_ts >= u.created
            ORDER BY zt.user_certified_ts ASC
        ) AS bank_transfers_data;
        $SQL$;
    EXECUTE format(query, transaction_info)
    INTO bank_transfers_data USING user_id;
    end_time = clock_timestamp();
    bank_transfers_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting card_transactions_data';
    start_time = clock_timestamp();
    query :=
        $SQL$        WITH depr_lr_ugly_transaction AS (
            SELECT
                CASE
                    WHEN "type" = 'PT' THEN 'Presentment/Charge'
                    WHEN "type" = 'PF' THEN 'Credit Card Refund By Merchant'
                END AS transaction_type,
                currencycode AS end_currency,
                ROUND(amount_cents/100.0, 2) AS end_amount,
                original_currency,
                ROUND(original_amount_cents / 100.0, 2) AS original_amount,
                exchange_rate,
                visible_ts AS transaction_date,
                merchant_name,
                merchant_city,
                category,
                note,
                tags
            FROM cmd_public.users u
            INNER JOIN (
                SELECT
                    tt.id,
                    tt.user_id,
                    tt."type",
                    tt.amount_cents,
                    tt.currencycode,
                    tt.exchange_rate,
                    original_currency,
                    original_amount_cents,
                    tt.visible_ts,
                    tt.merchant_name,
                    tt.merchant_city,
                    tt.created
                FROM monolith_private.ugly_transaction tt
                WHERE 1=1
                    AND tt.type in ('PT', 'PF') -- card transactions only
                    AND tt.created < '2022-01-01'::date
            ) tt
                ON tt.user_id = u.id
                AND tt.created >= u.created
            LEFT JOIN %I AS c
                ON c.id = tt.id
            WHERE u.id = $1
            ORDER BY visible_ts ASC
        ), astatium_transactions AS (
            SELECT
                CASE
                    WHEN ast_op.transaction_type in ('PRESENTMENT', 'PARTIAL_PRESENTMENT') THEN 'Presentment/Charge'
                    WHEN ast_op.transaction_type in ('PRESENTMENT_REFUND', 'CARD_TO_CARD_AUTHORIZATION') THEN 'Credit Card Refund By Merchant'
                END AS transaction_type,
                ast_op.booking_currency AS end_currency,
                ast_op.booking_amount AS end_amount,
                ast_op.original_currency,
                ast_op.original_amount,
                ast_op.exchange_rate,
                ast_op.story_first_operation_timestamp AS transaction_date,
                ast_op.merchant_name,
                ast_op.merchant_city,
                c.category,
                c.note,
                c.tags
            FROM astatium_private.operation ast_op
            LEFT JOIN %I AS c
                ON c.id = ast_op.id
            WHERE ast_op.created >= '2022-01-01'::date
                AND ast_op.transaction_type IN ('PRESENTMENT', 'PARTIAL_PRESENTMENT', 'PRESENTMENT_REFUND', 'CARD_TO_CARD_AUTHORIZATION')
                AND ast_op.card_user_id = $1
            ORDER BY ast_op.story_first_operation_timestamp ASC
        )
        SELECT to_jsonb(array_agg(card_transactions_data)) AS card_transactions_data
        FROM (
            SELECT * FROM depr_lr_ugly_transaction
            UNION ALL
            SELECT * FROM astatium_transactions
        ) card_transactions_data;
        $SQL$;
    EXECUTE format(query, transaction_info, transaction_info)
    INTO card_transactions_data USING user_id;
    end_time = clock_timestamp();
    card_transactions_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting transferwise_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        WITH old_tw_data AS (
            SELECT
                email AS sender_email,
                CASE
                    WHEN ttu.account_type = 'FULL' THEN 'Connected to existing TransferWise account'
                    WHEN ttu.account_type = 'SHADOW' THEN 'Created by N26'
                    ELSE 'Other'
                END AS sender_account_type,
                tw.original_currency,
                tw.original_amount,
                tw.destination_currency,
                tw.destination_amount,
                tw.exchange_rate,
                tw.fee_amount,
                tw.destination_country,
                tw.confirmation_timestamp,
                tw.estimated_delivery_date,
                tw.cancelled_timestamp,
                COALESCE(tw.reference_text, '') AS reference_text,
                tw.certified_ts
            FROM cmd_private.users urs
            INNER JOIN dynamo_private.transferwise_user ttu
                ON ttu.user_id = urs.id
            INNER JOIN (
                SELECT
                    'EUR' AS original_currency,
                    ROUND(source_amount_cents/100.0, 2) AS original_amount,
                    currency AS destination_currency,
                    ROUND(target_amount_cents/100.0, 2) AS destination_amount,
                    rate AS exchange_rate,
                    ROUND(fee_cents/100.0, 2) AS fee_amount,
                    three_letter AS destination_country,
                    certified_ts AS confirmation_timestamp,
                    estimated_delivery_date,
                    cancelled_ts AS cancelled_timestamp,
                    reference AS reference_text,
                    tw.user_id as user_id,
                    tw.certified_ts as certified_ts
                FROM dynamo_private.transferwise_transfer tw
                INNER JOIN public.dwh_country_codes cc
                    ON tw.country = cc.two_letter
                WHERE 1=1
                    AND tw.certified_ts IS NOT NULL
            ) tw
                ON tw.user_id = urs.id
            WHERE 1=1
                AND urs.id = $1
                AND tw.certified_ts >= urs.created
            ORDER BY tw.certified_ts ASC
        ), new_tw_data AS (
            SELECT
                users.email AS sender_email,
                NULL AS sender_account_type,
                tcs.code  AS original_currency,
                source_amount AS original_amount,
                tcd.code AS destination_currency,
                target_amount AS destination_amount,
                external_exchange_rate::numeric AS exchange_rate,
                external_fee AS fee_amount,
                NULL AS destination_country,
                CASE
                    WHEN status_id = 23 THEN tw.updated_at
                    ELSE NULL
                END AS confirmation_timestamp,
                CASE
                    WHEN status_id = 23 THEN tw.estimated_delivery_timestamp
                    ELSE NULL
                END AS estimated_delivery_timestamp,
                CASE
                    WHEN status_id = 22 THEN tw.updated_at
                    ELSE NULL
                END AS cancelled_timestamp,
                reference_text,
                tw.created_at as certified_ts
            FROM tourmaline_private.outgoing_payment AS tw
            INNER JOIN tourmaline_public.currency AS tcd
                ON tcd.id = tw.target_currency_id
            LEFT JOIN tourmaline_public.currency AS tcs
                ON tcs.id = tw.source_currency_id
            INNER JOIN cmd_private.users AS users
                ON users.id = tw.initiator_user_id
            WHERE 1=1
                AND tw.initiator_user_id = $1
                AND tw.created_at >= users.created
            ORDER BY tw.created ASC
        )
        SELECT to_jsonb(array_agg(transferwise_data)) AS transferwise_data
        FROM (
            SELECT * FROM old_tw_data
            UNION
            SELECT * FROM new_tw_data
        ) transferwise_data;
        $SQL$
    INTO transferwise_data USING user_id;
    end_time = clock_timestamp();
    transferwise_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting moneybeam_data';
    start_time = clock_timestamp();
    query :=
        $SQL$        SELECT to_jsonb(array_agg(moneybeam_data)) AS moneybeam_data
        FROM (
            SELECT
                tt.partner_name AS receiver,
                tt.bank_balance_impact AS amount,
                tt.currency AS currency,
                tt.user_certified_ts AS transaction_date,
                COALESCE(tt.reference_text, '') AS reference_text,
                c.category,
                c.note,
                c.tags
            FROM zirconium_private.transaction tt
            INNER JOIN carbonium_public.user_account AS ua
                ON tt.account_id = ua.account_id
            INNER JOIN carbonium_public.account_comp AS a
                ON ua.account_id = a.id
            LEFT JOIN carbonium_public.preferred_account pa
                ON a.id = pa.account_id
            LEFT JOIN %I AS c
                ON c.id = tt.id
            WHERE tt."type" in ('FT')
                AND tt.user_certified_ts IS NOT NULL
                AND ua.user_id = $1
                AND (
                    (a.role = 'PRIMARY')
                    OR (a.role = 'IGNORED'
                        AND a.type = 'CURRENT'
                        AND (a.is_internal = TRUE OR pa.account_id IS NOT NULL))
                )
            ORDER BY tt.user_certified_ts ASC
        ) moneybeam_data;
        $SQL$;
    EXECUTE format(query, transaction_info)
    INTO moneybeam_data USING user_id;
    end_time = clock_timestamp();
    moneybeam_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting cash26_data';
    start_time = clock_timestamp();
    query :=
        $SQL$        SELECT to_jsonb(array_agg(cash26_data)) AS cash26_data
        FROM (
            SELECT
                amount,
                redeemed,
                cash26_trx.created AS transaction_date,
                transaction_type,
                c.category,
                c.note,
                c.tags
            FROM cmd_public.users us
            INNER JOIN (
                SELECT
                    id,
                    user_id,
                    amount,
                    CASE
                        WHEN "status" = 'PAID' THEN updated
                        WHEN "status" != 'PAID' THEN NULL
                    END AS redeemed,
                    created,
                    CASE
                        WHEN "operation" = 'DEPOSIT' THEN 'Cash26 Deposit'
                        WHEN "operation" = 'WITHDRAW' THEN 'Cash26 Withdrawal'
                    END AS transaction_type
                FROM caffeine_private.transaction
            ) cash26_trx
                ON "user_id" = us.id
            LEFT JOIN %I AS c
                ON c.id = cash26_trx.id
            WHERE 1=1
                AND us.id = $1
            ORDER BY cash26_trx.created ASC
        ) cash26_data;
        $SQL$;
    EXECUTE format(query, transaction_info)
    INTO cash26_data USING user_id;
    end_time = clock_timestamp();
    cash26_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting savings_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        SELECT to_jsonb(array_agg(savings_data)) AS savings_data
        FROM (
            SELECT
                deposit_amount/1000 AS initial_deposit,
                months AS duration_months,
                ROUND(deposit_amount/1000 * (1+interest_rate/100)^(months/12), 2) AS payout,
                ROUND(deposit_amount/1000 * (1+interest_rate/100)^(months/12) - deposit_amount/1000, 2) AS profit,
                ROUND(interest_rate/100, 3) AS effective_rate,
                starting_date,
                end_date,
                CASE
                    WHEN bank_id = 'NFHBDE21' THEN 'NORDFINANZ BANK AKTIENGESELLSCHAFT'
                    WHEN bank_id = 'CMBRFR2B' THEN 'CREDIT MUTUEL ARKEA'
                    WHEN bank_id = 'FBNIGB2L' THEN 'FBN BANK (UK) LIMITED'
                    WHEN bank_id = 'EEUHEE2X' THEN 'AS SEB PANK'
                    WHEN bank_id = 'GREBDEH1' THEN 'GRENKE BANK AG'
                END AS partner_bank,
                CASE
                    WHEN bank_id = 'NFHBDE21' THEN 'Bremen, Germany'
                    WHEN bank_id = 'CMBRFR2B' THEN 'Brest, France'
                    WHEN bank_id = 'FBNIGB2L' THEN 'London, UK'
                    WHEN bank_id = 'EEUHEE2X' THEN 'Tallinn, Estonia'
                    WHEN bank_id = 'GREBDEH1' THEN 'Baden-Baden, Germany'
                END AS location_partner_bank
            FROM stannum_public.fixed_term_plan a
            INNER JOIN stannum_public.customer c
                ON a.customer_id=c.id
            INNER JOIN cmd_private.users b
                ON c.user_id=b.id
            WHERE 1=1
                AND b.id = $1
            ORDER BY starting_date, end_date ASC
        ) savings_data;
        $SQL$
    INTO savings_data USING user_id;
    end_time = clock_timestamp();
    savings_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting credit_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        SELECT to_jsonb(array_agg(credit_data)) AS credit_data
        FROM (
            SELECT
                cd.created AS draft_created_timestamp,
                disbursed AS loan_disbursed_timestamp,
                cancelled AS cancelled_by_user_timestamp,
                rejected AS draft_rejected_timestamp,
                cd.loan_asked_cents / 100 AS amount_requested,
                cd.loan_granted_cents / 100 AS amount_granted,
                co.rate AS nominal_rate,
                co.effective_rate AS effective_rate,
                CASE
                    WHEN cd.purpose_id = 0 THEN 'others'
                    WHEN cd.purpose_id = 1 THEN 'buying_car'
                    WHEN cd.purpose_id = 2 THEN 'furniture_renovation_moving'
                    WHEN cd.purpose_id = 3 THEN 'vacation'
                    WHEN cd.purpose_id = 4 THEN 'electronics'
                    WHEN cd.purpose_id = 5 THEN 'business_start'
                    WHEN cd.purpose_id = 6 THEN 'education'
                    WHEN cd.purpose_id = 7 THEN 'pay_other_credits'
                    WHEN cd.purpose_id = 8 THEN 'cover_account_or_overdraft'
                    ELSE 'N/A'
                END AS loan_purpose,
                co.duration AS payback_period_months,
                occupation,
                civil_status,
                dependants,
                CASE
                    WHEN is_main_earner IS TRUE THEN 'yes'
                    WHEN is_main_earner IS FALSE THEN 'no'
                END AS is_main_earner,
                CASE
                    WHEN has_real_estate IS TRUE THEN 'yes'
                    WHEN has_real_estate IS FALSE THEN 'no'
                END AS has_real_estate,
                housing_type,
                CASE
                    WHEN is_car_owner IS TRUE THEN 'yes'
                    WHEN is_car_owner IS FALSE THEN 'no'
                END AS is_car_owner,
                net_income_cents/100 AS monthly_income,
                child_support_cents/100 AS monthly_child_benefits,
                other_incomes_cents/100 AS monthly_other_income, (other_incomes_cents + net_income_cents + child_support_cents)/100 AS monthly_total_income,
                rent_and_mortgage_cents/100 AS monthly_rent,
                support_expenses_cents/100 AS family_expenses,
                insurance_and_savings_cents/100 AS insurance_expenses,
                debt_expenses_cents/100 AS credit_payments,
                leisure_and_entertainment_cents/100 AS leisure_and_entertainment,
                other_expenses_cents/100 AS other_expenses, (rent_and_mortgage_cents + support_expenses_cents + insurance_and_savings_cents + debt_expenses_cents + leisure_and_entertainment_cents + other_expenses_cents)/100 AS total_expenses
            FROM consumercredit_public.credit_draft cd
            INNER JOIN cmd_public.users u
                ON cd.user_id = u.id
            LEFT JOIN consumercredit_public.credit_offer co
                ON cd.offer_id = co.id
            LEFT JOIN (
                SELECT
                    row_number() over (partition by created ORDER BY created desc) rev,
                    *
                FROM consumercredit_private.questionnaire
            ) ccr
                ON ccr.user_id = cd.user_id
                AND rev = 1
            WHERE 1=1
                AND u.id = $1
            ORDER BY cd.created ASC
        ) credit_data;
        $SQL$
    INTO credit_data USING user_id;
    end_time = clock_timestamp();
    credit_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting invest_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        SELECT to_jsonb(array_agg(inv)) AS inv
        FROM (
            SELECT
                usr.id,
                initial_amount_cents / 100 AS initial_deposit_amount,
                monthly_amount_cents / 100 AS monthly_deposit_amount,
                starting_date AS initial_deposit_date,
                next_date monthly_deposit_date,
                "name" AS portfolio_choice,
                ROUND(balance, 2) AS current_balance
            FROM cmd_public.users usr
            INNER JOIN dynamo_private.saving_account inv
                ON usr.id = inv.user_id
            WHERE 1=1
                AND inv.id LIKE 'Vaamo_%'
                AND usr.id = $1
            ORDER BY starting_date
        ) inv;
        $SQL$
    INTO invest_data USING user_id;
    end_time = clock_timestamp();
    invest_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting invest_balances_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        SELECT to_jsonb(array_agg(inv_b)) AS inv_b
        FROM (
            SELECT
                acc."name" AS portfolio_choice,
                bb."date",
                ROUND(bb.profit_cents/100.0, 2) AS profit,
                ROUND(value, 2) AS historical_balance
            FROM dynamo_public.saving_account_balance bb
            INNER JOIN dynamo_private.saving_account acc
                ON acc.id = bb.account_id
            INNER JOIN cmd_private.users usr
                ON usr.id = acc.user_id
            WHERE 1=1
                AND account_id LIKE 'Vaamo_%'
                AND usr.id = $1
            ORDER BY 2, 3 ASC
        ) inv_b;
        $SQL$
    INTO invest_balances_data USING user_id;
    end_time = clock_timestamp();
    invest_balances_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting referrals_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        SELECT to_jsonb(array_agg(referrals_data)) AS invest_data
        FROM (
            SELECT
                b.invited_date,
                b.contact_type,
                ROUND(b.reward_amount_cents / 100.0, 2) AS reward_amount
            FROM cmd_public.users a
            INNER JOIN cmd_public.invited_user b
                ON a.id = b.user_id
            WHERE 1=1
                AND a.id = $1
            UNION ALL
            SELECT
                r.created AS invited_date,
                'PERSONAL_CODE' AS contact_type,
                CASE
                    WHEN r.status = 'REWARDED' THEN campaign.referee_reward_amount
                    ELSE 0
                END AS reward_amount
            FROM uranium_public.referral AS r
            INNER JOIN uranium_public.referral_code AS code
                ON r.referral_code_id = code.id
            INNER JOIN uranium_public.referral_campaign AS campaign
                ON r.referral_campaign_id = campaign.id
            WHERE 1=1
                AND code.user_id = $1
            ORDER BY invited_date ASC
        ) referrals_data;
        $SQL$
    INTO referrals_data USING user_id;
    end_time = clock_timestamp();
    referrals_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting premium_card_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        SELECT to_jsonb(array_agg(premium_card_data)) AS premium_card_data
        FROM (
            SELECT
                product_id,
                subscription_valid_from,
                subscription_valid_until
            FROM product_public.userproduct
            WHERE current_date BETWEEN subscription_valid_from AND subscription_valid_until
                AND status in ('ACTIVE', 'TO_BE_CANCELLED')
                AND product_id != 'MAESTRO_CARD'
                AND user_id = $1
            ORDER BY 2, 3 ASC
        ) premium_card_data;
        $SQL$
    INTO premium_card_data USING user_id;
    end_time = clock_timestamp();
    premium_card_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting internal_fee_data';
    start_time = clock_timestamp();
    query :=
        $SQL$        SELECT to_jsonb(array_agg(internal_fee_data)) AS internal_fee_data
        FROM (
            SELECT
                amount,
                currency,
                transaction_date,
                COALESCE(reference_text, '') AS reference_text,
                category,
                note,
                tags
            FROM cmd_public.users u
            INNER JOIN (
                SELECT
                    zt.bank_balance_impact AS amount,
                    zt.currency,
                    zt.user_certified_ts AS transaction_date,
                    zt.reference_text,
                    ua.user_id,
                    zt.created,
                    c.category,
                    c.note,
                    c.tags
                FROM zirconium_private.transaction AS zt
                INNER JOIN carbonium_public.user_account AS ua
                    ON zt.account_id = ua.account_id
                    AND ua.user_id = $1
                INNER JOIN carbonium_public.account_comp AS a
                    ON ua.account_id = a.id
                LEFT JOIN carbonium_public.preferred_account pa
                    ON a.id = pa.account_id
                LEFT JOIN %I AS c
                    ON c.id = zt.id
                WHERE 1=1
                    AND zt."type" = 'WEE'
                    AND (
                        (a.role = 'PRIMARY')
                        OR (a.role = 'IGNORED'
                            AND a.type = 'CURRENT'
                            AND (a.is_internal = TRUE OR pa.account_id IS NOT NULL))
                    )
            ) tr
                ON tr.user_id = u.id
            WHERE 1=1
                AND tr.created >= u.created
            ORDER BY transaction_date ASC
        ) internal_fee_data;
        $SQL$;
    EXECUTE format(query, transaction_info)
    INTO internal_fee_data USING user_id;
    end_time = clock_timestamp();
    internal_fee_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting insurance_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        SELECT to_jsonb(array_agg(insurance_data)) AS insurance_data
        FROM (
            SELECT DISTINCT
                default_name AS insurance_category,
                prov_name AS insurance_provider,
                ic.valid_from
            FROM cmd_public.users usr
            INNER JOIN public.ins_mandate_mapping mm
                ON mm.user_id = usr.id
            INNER JOIN public.ins_mandate_store ms
                ON mm.mandate_id = ms.mandate_id
            INNER JOIN public.ins_category ic
                ON ic.ident = ms.payload_categoriy_ident
            INNER JOIN public.ins_provider ip
                ON ip.ident = ms.payload_provider_ident
            WHERE 1=1
                AND usr.id = $1
            ORDER BY ic.valid_from ASC
        ) insurance_data;
        $SQL$
    INTO insurance_data USING user_id;
    end_time = clock_timestamp();
    insurance_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting overdraft_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        SELECT to_jsonb(array_agg(overdraft_data)) AS overdraft_data
        FROM (
            SELECT
                CASE
                    WHEN ovd.status = 'ENABLED' THEN 'yes'
                    ELSE 'no'
                END AS overdraft_enabled,
                mmb.overdraft_amount_cents/100.0 AS overdraft_amount,
                ROUND(mmb.overdraft_interest_accrued, 2) overdraft_interest_accrued_not_yet_charged,
                COALESCE(ovd.user_amount_cents/100.0, ovd.amount_cents/100.0) overdraft_limit
            FROM cmd_public.users usr
            INNER JOIN mambu_public.client client
                ON client.id = replace(usr.id::text, '-', '')
            INNER JOIN mambu_public.savings_account mmb
                ON mmb.account_holder_key = client.encoded_key
            INNER JOIN plutonium_public.overdraft ovd
                ON ovd.user_id = usr.id
            WHERE 1=1
                AND usr.id = $1
                AND mmb.account_holder_type = 'CLIENT' -- to exclude Spaces sub-accounts
                AND mmb.product_type_key IN (
                    '8a2a978d50adacef0150b351c450146c',
                    '8a868e616933269d016933c0cad757ee',
                    '8a868eb76aba9592016abb92d4bf78fa',
                    '8a868e906e63df62016e653681366e40'
                )
        ) overdraft_data;
        $SQL$
    INTO overdraft_data USING user_id;
    end_time = clock_timestamp();
    overdraft_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting spaces_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        SELECT to_jsonb(array_agg(spaces_data)) AS spaces_data
        FROM(
            SELECT
                s.account_id AS "space_id",
                s.space_name,
                CASE
                    WHEN s.is_primary THEN 'yes'
                    ELSE 'no'
                END AS "is_primary",
                g.amount_cents/100.00 AS "space_goal",
                s.status,
                s.created AS "space_opening_date",
                CASE
                    WHEN s.status = 'CLOSED' THEN s.updated
                    ELSE NULL
                END AS "space_closing_date",
                COALESCE(sa.balance_cents, sa_uk.balance_cents) / 100.0 current_balance
            FROM wolframium_private.space AS s
            INNER JOIN (
                SELECT
                    space_id,
                    COUNT(*)
                FROM wolframium_public.member
                WHERE user_id = $1
                GROUP BY 1
                HAVING COUNT(*) < 2
            ) AS m
                ON s.id = m.space_id
                AND NOT s.is_primary
            LEFT JOIN wolframium_public.goal AS g
                ON s.id = g.space_id
            LEFT JOIN mambu_public.savings_account AS sa
                ON replace(s.account_id, '-', '') = sa.id
            LEFT JOIN mambu_public.uk_savings_account AS sa_uk
                ON s.account_id = sa_uk.id
            ORDER BY s.created, s.updated ASC
        ) spaces_data;
        $SQL$
    INTO spaces_data USING user_id;
    end_time = clock_timestamp();
    spaces_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting spaces_transaction_data';
    start_time = clock_timestamp();
    query :=
        $SQL$        SELECT to_jsonb(array_agg(spaces_transaction_data)) AS spaces_transaction_data
        FROM (
            SELECT
                tx.created AS "tx_date",
                tx.account_id AS space_id,
                tx.account_role,
                tx.amount_cents/100.0 AS amount,
                tx.currency,
                COALESCE(tx.reference_text, '') AS reference_text,
                CASE
                    WHEN tx."type" = 'CT' THEN 'credit transfer'
                    WHEN tx."type" = 'DT' THEN 'debit transfer'
                    ELSE tx."type"
                END AS tx_type,
                c.category,
                c.note,
                c.tags
            FROM argentum_private.completed_transaction AS tx
            INNER JOIN wolframium_public.space AS s
                ON tx.account_id = s.account_id
                AND tx.user_id = $1
            LEFT JOIN %I AS c
                ON c.id = tx.id
            INNER JOIN (
                SELECT
                    space_id,
                    COUNT(*)
                FROM wolframium_public.member
                WHERE user_id = $1
                GROUP BY 1
                HAVING COUNT(*) < 2
            ) AS m
                ON s.id = m.space_id
                AND s.user_id = $1
            UNION ALL
            SELECT
                tx.created AS "tx_date",
                tx.account_id AS space_id,
                tx.account_role,
                tx.amount_cents/100.0 AS amount,
                tx.currency,
                COALESCE(tx.reference_text, '') AS reference_text,
                CASE
                    WHEN tx."type" = 'CT' THEN 'credit transfer'
                    WHEN tx."type" = 'DT' THEN 'debit transfer'
                    ELSE tx."type"
                END AS tx_type,
                c.category,
                c.note,
                c.tags
            FROM argentum_private.transaction_details AS tx
            INNER JOIN wolframium_public.space AS s
                ON tx.account_id = s.account_id
                AND tx.user_id = $1
            LEFT JOIN %I AS c
                ON c.id = tx.id
            INNER JOIN (
                SELECT
                    space_id,
                    COUNT(*)
                FROM wolframium_public.member
                WHERE user_id = $1
                GROUP BY 1
                HAVING COUNT(*) < 2
            ) AS m
                ON s.account_id = m.space_id
            ORDER BY tx_date ASC
        ) spaces_transaction_data;
        $SQL$;
    EXECUTE format(query, transaction_info, transaction_info)
    INTO spaces_transaction_data USING user_id;
    end_time = clock_timestamp();
    spaces_transaction_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting rules_data';
    start_time = clock_timestamp();
    EXECUTE
        $SQL$        SELECT to_jsonb(array_agg(rules_data)) AS rules_data
        FROM (
            SELECT
                ar.name AS rule_name,
                ar.created AS rule_created_ts,
                dtt.start_date_time AS start_rule_ts,
                dtt.frequency,
                c.currency,
                smta.amount_cents / 100.0 AS amount_to_transfer,
                ws.space_name AS source_space_name,
                wd.space_name AS destination_space_name
            FROM copernicium_public.automated_rule ar
            INNER JOIN copernicium_public.spaces_money_transfer_action smta
                ON ar.id = smta.rule_id
            INNER JOIN wolframium_private.space ws
                ON ws.id = smta.source_space_id -- source space
            INNER JOIN wolframium_private.space wd
                ON wd.id = smta.destination_space_id -- destination space
            INNER JOIN copernicium_public.date_time_trigger dtt
                ON dtt.rule_id = ar.id
            INNER JOIN carbonium_public.account_comp c
                ON c.id = ws.account_id
            WHERE ar.user_id = $1
            ORDER BY ar.created ASC
        ) rules_data;
        $SQL$
    INTO rules_data USING user_id;
    end_time = clock_timestamp();
    rules_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    RAISE NOTICE 'getting crypto_data';
    start_time = clock_timestamp();
    query :=
        $SQL$        SELECT to_jsonb(array_agg(crypto_data)) AS crypto_data
        FROM (
            SELECT
                t.id,
                t.crypto_user_account_id,
                t.transaction_status,
                t.transaction_type,
                t.currency,
                t.fiat_amount,
                t.asset_amount,
                t.user_percentage_fee,
                t.fee_amount,
                t.fee_settlement_amount,
                t.fee_transaction_id,
                t.asset_code,
                t.asset_price,
                t.failure_notes,
                t.changed_by,
                t.created,
                t.updated,
                c.category,
                c.note,
                c.tags
            FROM magneton_private.crypto_trading_transaction t
            INNER JOIN magneton_private.crypto_user_account a
                ON a.id = t.crypto_user_account_id
            LEFT JOIN %I AS c
                ON c.id = t.id
            WHERE a.user_id::varchar = $1
            ORDER BY t.created ASC
        ) crypto_data;
        $SQL$;
    EXECUTE format(query, transaction_info)
    INTO crypto_data USING user_id;
    end_time = clock_timestamp();
    crypto_data_time = EXTRACT(EPOCH FROM (end_time - start_time));
    RAISE NOTICE 'completed in %s', TO_CHAR((end_time - start_time), 'HH24:MI:SS:MS');

    routine_end = clock_timestamp();

    INSERT INTO etl_admin.gdpr_export_logs (
        user_id,
        started,
        finished,
        metadata
    ) VALUES (
         $1,
         routine_start,
         routine_end,
         jsonb_build_object (
            'accountData', account_data_time,
            'bankTransfers', bank_transfers_data_time,
            'cardTransactions', card_transactions_data_time,
            'transferWiseData', transferwise_data_time,
            'moneyBeamData', moneybeam_data_time,
            'cash26Data', cash26_data_time,
            'savingsData', savings_data_time,
            'creditData', credit_data_time,
            'investData', invest_data_time,
            'investBalanceData', invest_balances_data_time,
            'referralsData', referrals_data_time,
            'premiumCardData', premium_card_data_time,
            'internalFeeData', internal_fee_data_time,
            'insuranceData', insurance_data_time,
            'overdraftData', overdraft_data_time,
            'spacesData', spaces_data_time,
            'spacesTransactionData', spaces_transaction_data_time,
            'rulesData', rules_data_time,
            'cryptoData', crypto_data_time
         )
    );

    payload := jsonb_build_object(
        'accountData', account_data,
        'bankTransfers', bank_transfers_data,
        'cardTransactions', card_transactions_data,
        'transferWiseData', transferwise_data,
        'moneyBeamData', moneybeam_data,
        'cash26Data', cash26_data,
        'savingsData', savings_data,
        'creditData', credit_data,
        'investData', invest_data,
        'investBalanceData', invest_balances_data,
        'referralsData', referrals_data,
        'premiumCardData', premium_card_data,
        'internalFeeData', internal_fee_data,
        'insuranceData', insurance_data,
        'overdraftData', overdraft_data,
        'spacesData', spaces_data,
        'spacesTransactionData', spaces_transaction_data,
        'rulesData', rules_data,
        'cryptoData', crypto_data
    );

    RETURN payload;
END
$$;

ALTER FUNCTION etl_admin.gdpr_export(text) OWNER TO data_admin;

GRANT EXECUTE ON FUNCTION etl_admin.gdpr_export(text) TO master;

GRANT EXECUTE ON FUNCTION etl_admin.gdpr_export(text) TO data_admin;

REVOKE ALL ON FUNCTION etl_admin.gdpr_export(text) FROM public;

GRANT EXECUTE ON FUNCTION etl_admin.gdpr_export(text) TO radon_reader;

GRANT INSERT ON etl_admin.gdpr_export_logs TO radon_reader;

GRANT USAGE ON etl_admin.gdpr_export_logs_id_seq TO radon_reader;
