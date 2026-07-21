from schemas.auth import AccessTier
from schemas.predicate import Intent

REFUSAL_OFF_TOPIC = (
    "I'm a bank knowledge assistant and can only help with questions about "
    "our products, policies, and your account information. "
    "Please rephrase your question within that scope."
)

REFUSAL_UNAUTHORIZED = (
    "Your session could not be verified. Please sign in again to continue."
)

CLARIFY_AMBIGUOUS = (
    "I need a bit more detail to answer accurately. "
    "Could you specify which account or product you're asking about?"
)

UNABLE_TO_VERIFY = (
    "I found relevant information but could not verify all details in my response. "
    "Please contact customer support for a confirmed answer."
)

TIER_DENIED = (
    "This information requires a higher access level than your current session. "
    "Please sign in with appropriate credentials."
)

INTENT_DISCLAIMERS: dict[Intent, str] = {
    Intent.BALANCE_INQUIRY: (
        "\n\n---\nDisclaimer: Balance figures are as of the query time and may not "
        "reflect pending transactions. This is not financial advice."
    ),
    Intent.RATE_INQUIRY: (
        "\n\n---\nDisclaimer: Rates are subject to change. This is not financial advice."
    ),
    Intent.TRANSACTION_HISTORY: (
        "\n\n---\nDisclaimer: Transaction history is provided for informational purposes only."
    ),
    Intent.PRODUCT_INFO: (
        "\n\n---\nDisclaimer: Product terms may vary. See official documentation for details."
    ),
    Intent.OFF_TOPIC: "",
}

TIER_DISCLAIMERS: dict[AccessTier, str] = {
    AccessTier.PUBLIC: "\n\n---\nPublic information only. Sign in for account-specific details.",
    AccessTier.INTERNAL: "\n\n---\nInternal use only. Do not share outside the organization.",
    AccessTier.PERSONAL: "\n\n---\nPersonal account information. Keep confidential.",
}

INTERNAL_MARKER = "[INTERNAL]"
