"""Merge the Batch 2 chain (0018-0021) and the regional destination chain (rd01-rd05). No schema change.

The two chains touch disjoint tables and columns (accounts, policies, deletions and referral source against
destination publication, curation, duplicate reviews, reviewed hours and observation time), so nothing needs
reconciling here. Works whichever chain a database already has; downgrade returns to the two heads."""

revision = "mrg01"
down_revision = ("0021", "rd05")


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
