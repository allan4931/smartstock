"""Role rules with no Django imports, so they can be unit-tested directly."""
ROLE_PERMS = {
    "owner": {"*"}, "admin": {"*"},
    "manager": {"products.*", "categories.*", "stock.*", "sales.*", "customers.*", "suppliers.*", "expenses.view", "expenses.create", "transactions.view", "reports.view", "members.view", "assistant.use"},
    "cashier": {"products.view", "sales.create", "sales.view", "customers.view"},  # refunds and discounts need an admin-granted permission
    "stock_controller": {"assistant.use", "suppliers.view", "suppliers.create", "products.*", "categories.*", "stock.*", "reports.view"},
    "accountant": {"assistant.use", "suppliers.view", "suppliers.payment", "customers.view", "customers.payment", "transactions.*", "expenses.*", "accounting.*", "reports.*"},
}

def can_assign(actor_role, current_role, new_role):
    """Who may change someone's role. Ownership transfer is a separate owner-only flow, not handled here."""
    if actor_role not in ("owner", "admin") or new_role not in ROLE_PERMS:
        return False
    if current_role == "owner" or new_role == "owner":
        return False
    if actor_role == "admin" and "admin" in (current_role, new_role):
        return False  # only the owner manages administrators
    return True

def can_manage(actor_role, target_role):
    """Who may suspend or remove a member."""
    return actor_role in ("owner", "admin") and target_role != "owner" and not (actor_role == "admin" and target_role == "admin")

def invite_error(actor_role, email, role):
    """Why an invitation is not allowed, or None. Only the owner may invite administrators."""
    from .settings_rules import EMAIL
    if not EMAIL.match((email or "").strip()):
        return "Enter a valid email address."
    if not can_assign(actor_role, "cashier", role):
        return "You cannot invite someone with that role."
    return None

def has_permission(role, extra, perm):
    """The single place that decides whether a role plus any extra grants allows `perm` (e.g. "sales.refund")."""
    allowed = set(ROLE_PERMS.get(role, set())) | set(extra or [])
    return "*" in allowed or perm in allowed or perm.split(".")[0] + ".*" in allowed

# Permissions an admin may grant to one person on top of their role. Team, settings and ownership powers
# (members.*, settings.*, audit.view, invitations) are deliberately absent: they can only come from a role.
PERMISSION_GROUPS = [
    ("Products and stock", [("products.view", "View products"), ("products.create", "Add products"), ("products.edit", "Edit and archive products"),
                            ("categories.view", "View categories"), ("categories.create", "Add categories"), ("categories.edit", "Rename and archive categories"),
                            ("stock.view", "View stock history"), ("stock.create", "Receive, remove and count stock")]),
    ("Sales", [("sales.view", "View sales and receipts"), ("sales.create", "Make sales"), ("sales.discount", "Give discounts"),
               ("sales.credit", "Sell on credit"), ("sales.refund", "Refund sales")]),
    ("Customers and suppliers", [("customers.view", "View customers"), ("customers.create", "Add customers"), ("customers.payment", "Record customer payments"),
                                 ("suppliers.view", "View suppliers"), ("suppliers.create", "Add suppliers"), ("suppliers.payment", "Pay suppliers")]),
    ("Money and reports", [("expenses.view", "View expenses"), ("expenses.create", "Record expenses"), ("transactions.view", "View all activity"),
                           ("reports.view", "View reports"), ("reports.export", "Export CSV files"),
                           ("accounting.view", "View journal entries"), ("accounting.create", "Post journal entries")]),
    ("Assistant", [("assistant.use", "Use the AI assistant")]),
]
GRANTABLE = {key for _, perms in PERMISSION_GROUPS for key, _ in perms}

def clean_extra_perms(value):
    if not isinstance(value, list):
        raise ValueError("Permissions must be a list.")
    if any(not isinstance(p, str) or p not in GRANTABLE for p in value):
        raise ValueError("Unknown or restricted permission.")
    return sorted(set(value))

def role_grants(role):
    return sorted(p for p in GRANTABLE if has_permission(role, [], p))

def effective_perms(role, extra):
    """Every grantable permission this member actually has (role plus extra grants); the web app uses it to show only usable controls."""
    return sorted(p for p in GRANTABLE if has_permission(role, extra, p))
