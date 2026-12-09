import sqlite3

import pytest

from data.seed_sqlite import seed


def test_seed_scenarios(tmp_path):
    db = tmp_path / "live.db"
    counts = seed(db)
    assert counts["assets"] == 12
    con = sqlite3.connect(db)
    # S1 : deux serveurs avec xz-utils vulnérable, dont un exposé
    rows = con.execute(
        "SELECT s.hostname, a.internet_exposed FROM software s JOIN assets a USING(hostname)"
        " WHERE product='xz-utils' AND version IN ('5.6.0','5.6.1') ORDER BY 1").fetchall()
    assert rows == [("build-02", 0), ("web-prod-03", 1)]
    # S2 : une vulnérabilité ouverte dépasse son SLA à la date de référence
    overdue = con.execute(
        "SELECT hostname FROM vulnerabilities WHERE status='open' AND sla_due < '2026-12-09'").fetchall()
    assert overdue == [("mail-01",)]


def test_four_eyes_enforced_in_db(tmp_path):
    db = tmp_path / "live.db"
    seed(db)
    con = sqlite3.connect(db)
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO tickets VALUES ('T1','remediation','approved','tfaure','tfaure',NULL,'2026-12-09','{}')")
