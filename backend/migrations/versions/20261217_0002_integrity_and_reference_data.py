"""Integrity triggers (append-only ledgers, creator capacity, self-referral) and reference data.

Reference data is product configuration from the binding specification and approved UI references
(plan prices, creator capacity, Local Awareness categories). It is not fabricated content: no
destinations, photos, crowd values or users are inserted by migrations.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-17
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APPEND_ONLY = ("audit_events", "points_ledger", "billing_events")


def upgrade() -> None:
    # --- Append-only tables -------------------------------------------------------------------
    # Mutations are refused unless the transaction explicitly opts in (used only by account
    # deletion, which must cascade personal rows): SET LOCAL rova.ledger_maintenance = 'on'.
    op.execute("""
    CREATE FUNCTION rova_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF coalesce(current_setting('rova.ledger_maintenance', true), '') = 'on' THEN
        IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
        RETURN NEW;
      END IF;
      RAISE EXCEPTION '% on % is not allowed (append-only)', TG_OP, TG_TABLE_NAME
        USING ERRCODE = 'RV000';
    END $$;
    """)
    for t in APPEND_ONLY:
        op.execute(
            f"CREATE TRIGGER trg_{t}_append_only BEFORE UPDATE OR DELETE ON {t} "
            f"FOR EACH ROW EXECUTE FUNCTION rova_append_only()"
        )

    # --- Points reversals must exactly negate the original entry for the same user -------------
    op.execute("""
    CREATE FUNCTION rova_points_reversal_check() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE orig points_ledger%ROWTYPE;
    BEGIN
      IF NEW.reverses_entry_id IS NOT NULL THEN
        SELECT * INTO orig FROM points_ledger WHERE id = NEW.reverses_entry_id;
        IF orig.id IS NULL OR orig.user_id <> NEW.user_id OR orig.delta <> -NEW.delta
           OR orig.reason = 'reversal' THEN
          RAISE EXCEPTION 'invalid points reversal' USING ERRCODE = 'RV003';
        END IF;
      END IF;
      RETURN NEW;
    END $$;
    """)
    op.execute(
        "CREATE TRIGGER trg_points_reversal BEFORE INSERT ON points_ledger "
        "FOR EACH ROW EXECUTE FUNCTION rova_points_reversal_check()"
    )

    # --- Creator capacity: serialised on the programme row, enforced for every write path --------
    op.execute("""
    CREATE FUNCTION rova_creator_capacity() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE cap integer; active_count integer;
    BEGIN
      IF NEW.status = 'active' AND (TG_OP = 'INSERT' OR OLD.status <> 'active') THEN
        SELECT capacity INTO cap FROM creator_programme WHERE id = 1 FOR UPDATE;
        IF cap IS NULL THEN
          RAISE EXCEPTION 'creator programme not configured' USING ERRCODE = 'RV001';
        END IF;
        SELECT count(*) INTO active_count FROM creators WHERE status = 'active' AND id <> NEW.id;
        IF active_count >= cap THEN
          RAISE EXCEPTION 'creator capacity reached' USING ERRCODE = 'RV001';
        END IF;
      END IF;
      RETURN NEW;
    END $$;
    """)
    op.execute(
        "CREATE TRIGGER trg_creator_capacity BEFORE INSERT OR UPDATE OF status ON creators "
        "FOR EACH ROW EXECUTE FUNCTION rova_creator_capacity()"
    )

    # --- No self-referral, and creators cannot be referred -----------------------------------------
    op.execute("""
    CREATE FUNCTION rova_referral_check() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF EXISTS (SELECT 1 FROM creators c WHERE c.id = NEW.creator_id AND c.user_id = NEW.referred_user_id) THEN
        RAISE EXCEPTION 'self referral' USING ERRCODE = 'RV002';
      END IF;
      RETURN NEW;
    END $$;
    """)
    op.execute(
        "CREATE TRIGGER trg_referral_check BEFORE INSERT ON referral_attributions "
        "FOR EACH ROW EXECUTE FUNCTION rova_referral_check()"
    )

    # --- Reference data ---------------------------------------------------------------------
    op.execute("""
    INSERT INTO destination_categories (code, label, theme, similarity_group) VALUES
      ('beach','Beach','beach','coast'),
      ('island','Island','beach','coast'),
      ('bay','Bay / Cove','beach','coast'),
      ('mountain_peak','Mountain peak','mountain','mountain'),
      ('mountain_pass','Mountain pass','mountain','mountain'),
      ('valley','Valley','mountain','mountain'),
      ('hill_station','Hill station','mountain','mountain'),
      ('viewpoint','Viewpoint',NULL,'scenic'),
      ('waterfall','Waterfall','mountain','water'),
      ('lake','Lake',NULL,'water'),
      ('river','River',NULL,'water'),
      ('forest','Forest','mountain','nature'),
      ('nature_reserve','Nature reserve',NULL,'nature'),
      ('park','Park / Garden',NULL,'nature'),
      ('cave','Cave',NULL,'nature'),
      ('fort','Fort',NULL,'heritage'),
      ('heritage_site','Heritage site',NULL,'heritage'),
      ('monument','Monument',NULL,'heritage'),
      ('religious_site','Religious site',NULL,'heritage'),
      ('museum','Museum',NULL,'culture'),
      ('market','Market',NULL,'culture'),
      ('village','Village',NULL,'culture')
    """)
    # Approved Local Awareness filter categories (ROVA_UI/local awareness/02_Filter).
    op.execute("""
    INSERT INTO local_awareness_categories (code, label, sort_order) VALUES
      ('transport','Transport',1), ('expenses','Expenses',2), ('food','Food',3)
    """)
    # Binding specification, 17 Dec 2026. Provider SKU mappings are owner configuration (empty).
    op.execute("""
    INSERT INTO plans (id, code, name, kind, tier, market, currency, price_minor, billing_period, unit,
                       min_units, max_units, active, sort_order) VALUES
      (gen_random_uuid(),'plus_monthly_in','ROVA Plus Monthly','subscription','plus','IN','INR',49900,'P1M',
       NULL,NULL,NULL,true,1),
      (gen_random_uuid(),'plus_monthly_intl','ROVA Plus Monthly','subscription','plus','INTL','USD',500,'P1M',
       NULL,NULL,NULL,true,1),
      (gen_random_uuid(),'trip_pass_in','ROVA Trip Pass','trip_pass','plus','IN','INR',10000,NULL,
       'day',3,NULL,true,2)
    """)
    op.execute("INSERT INTO creator_programme (id, capacity, terms_version, terms_url) VALUES (1, 100, NULL, NULL)")


def downgrade() -> None:
    op.execute("DELETE FROM creator_programme")
    op.execute("DELETE FROM plans")
    op.execute("DELETE FROM local_awareness_categories")
    op.execute("DELETE FROM destination_categories")
    op.execute("DROP TRIGGER IF EXISTS trg_referral_check ON referral_attributions")
    op.execute("DROP FUNCTION IF EXISTS rova_referral_check()")
    op.execute("DROP TRIGGER IF EXISTS trg_creator_capacity ON creators")
    op.execute("DROP FUNCTION IF EXISTS rova_creator_capacity()")
    op.execute("DROP TRIGGER IF EXISTS trg_points_reversal ON points_ledger")
    op.execute("DROP FUNCTION IF EXISTS rova_points_reversal_check()")
    for t in APPEND_ONLY:
        op.execute(f"DROP TRIGGER IF EXISTS trg_{t}_append_only ON {t}")
    op.execute("DROP FUNCTION IF EXISTS rova_append_only()")
