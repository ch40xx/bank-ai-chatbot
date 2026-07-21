// bank_query_rules.dsl v1.0.0
// Immutable rule templates — SQL text is fixed; only bound parameters vary at runtime.

rule balance_inquiry {
    intent: "balance_inquiry"
    tier_required: "personal"
    sql: "SELECT account_ref, balance, currency, as_of FROM accounts WHERE user_id = %(user_id)s AND account_ref = %(account_ref)s"
    params: [user_id, account_ref]
}

rule balance_inquiry_all {
    intent: "balance_inquiry"
    tier_required: "personal"
    sql: "SELECT account_ref, balance, currency, as_of FROM accounts WHERE user_id = %(user_id)s"
    params: [user_id]
}

rule rate_inquiry {
    intent: "rate_inquiry"
    tier_required: "personal"
    sql: "SELECT account_ref, rate_type, rate_value, effective_date FROM account_rates WHERE user_id = %(user_id)s AND account_ref = %(account_ref)s"
    params: [user_id, account_ref]
}

rule rate_inquiry_product {
    intent: "rate_inquiry"
    tier_required: "public"
    sql: "SELECT product_code, rate_type, rate_value, effective_date FROM product_rates WHERE product_code = %(product_code)s"
    params: [product_code]
}

rule transaction_history {
    intent: "transaction_history"
    tier_required: "personal"
    sql: "SELECT txn_id, txn_date, amount, description FROM transactions WHERE user_id = %(user_id)s AND account_ref = %(account_ref)s ORDER BY txn_date DESC LIMIT %(limit)s"
    params: [user_id, account_ref, limit]
}

rule product_info {
    intent: "product_info"
    tier_required: "public"
    sql: "SELECT product_code, name, description, min_balance FROM products WHERE product_code = %(product_code)s"
    params: [product_code]
}

rule product_info_all {
    intent: "product_info"
    tier_required: "public"
    sql: "SELECT product_code, name, description, min_balance FROM products ORDER BY product_code"
    params: []
}
