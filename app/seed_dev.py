#!/usr/bin/env python
"""
Development seed script — populate the database with realistic test data.

Usage (from the app/ directory):
    python seed_dev.py

Safe to re-run: skips creation if data already exists (checks for the
sentinel admin user).  Pass --reset to wipe all seeded rows first.
"""

# ---------------------------------------------------------------------------
# Bootstrap Flask app context
# ---------------------------------------------------------------------------
import os
import secrets
import sys
from datetime import date, datetime, timedelta, timezone

app_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(app_dir)
os.chdir(app_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

from app import create_app

app = create_app()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _qr():
    return secrets.token_hex(16)


def _dt(days_ago=0, hour=10, minute=0):
    base = datetime.now(timezone.utc) - timedelta(days=days_ago)
    return base.replace(hour=hour, minute=minute, second=0, microsecond=0)


# ---------------------------------------------------------------------------
# Seed
# ---------------------------------------------------------------------------


def seed(reset=False):
    from werkzeug.security import generate_password_hash

    from app.api.attachments import cleanup_repair_attachments
    from app.extensions import db
    from app.models import (
        AppConfig,
        Customer,
        PinState,
        Repair,
        RepairAttachment,
        RepairLog,
        Setting,
        User,
        VdeTest,
    )
    from app.services.pin_service import hash_pin_code

    with app.app_context():
        if reset:
            print("Resetting seeded data …")
            repair_ids = [repair_id for (repair_id,) in db.session.query(Repair.id).all()]
            VdeTest.query.delete()
            RepairAttachment.query.delete()
            RepairLog.query.delete()
            Repair.query.delete()
            Customer.query.delete()
            User.query.delete()
            db.session.commit()
            for repair_id in repair_ids:
                cleanup_repair_attachments(repair_id)
            print("  done.")

        # Guard: skip if hans.mueller already present
        if User.query.filter_by(username="hans.mueller").first():
            print("Seed data already present. Use --reset to re-seed.")
            return

        # ------------------------------------------------------------------
        # Users
        # ------------------------------------------------------------------
        admin = User(
            username="admin",
            vorname="Admin",
            nachname="User",
            email="admin@repaircafe.local",
            password_hash=generate_password_hash("admin123"),
            is_admin=True,
            is_active=True,
            pin_code_hash=hash_pin_code("111111"),
            created_at=_dt(30),
        )
        db.session.query(User).filter_by(username=admin.username).delete()  # ensure idempotent
        hans = User(
            username="hans.mueller",
            vorname="Hans",
            nachname="Müller",
            email="hans@repaircafe.local",
            password_hash=generate_password_hash("test123"),
            is_admin=False,
            is_active=True,
            pin_code_hash=hash_pin_code("123456"),
            created_at=_dt(20),
        )
        erika = User(
            username="erika.schmidt",
            vorname="Erika",
            nachname="Schmidt",
            email="erika@repaircafe.local",
            password_hash=generate_password_hash("test123"),
            is_admin=False,
            is_active=True,
            pin_code_hash=hash_pin_code("222222"),
            created_at=_dt(20),
        )
        db.session.add_all([admin, hans, erika])
        db.session.flush()  # get IDs
        pin_state = db.session.get(PinState, 1)
        if pin_state is None:
            db.session.add(PinState(id=1, mode="local"))
        else:
            pin_state.mode = "local"
        print(f"  Users: {admin.username}, {hans.username}, {erika.username}")

        # Only initialize the handover choice for an empty development seed.
        if not Customer.query.first() and not Repair.query.first():
            handover_setting = db.session.get(AppConfig, "general.repair_handover_enabled")
            if handover_setting is None:
                db.session.add(AppConfig(key="general.repair_handover_enabled", value="true"))
            else:
                handover_setting.value = "true"

        # ------------------------------------------------------------------
        # Customers
        # ------------------------------------------------------------------
        kurt = Customer(
            vorname="Kurt",
            nachname="Wagner",
            telefon="0151-11223344",
            email="kurt@example.com",
            created_at=_dt(15),
        )
        maria = Customer(
            vorname="Maria",
            nachname="Hoffmann",
            telefon="0176-55667788",
            email=None,
            created_at=_dt(10),
        )
        peter = Customer(
            vorname="Peter",
            nachname="Klein",
            telefon="0170-99887766",
            created_at=_dt(8),
        )
        sabine = Customer(
            vorname="Sabine",
            nachname="Braun",
            telefon="0160-12345678",
            created_at=_dt(25),
        )
        georg = Customer(
            vorname="Georg",
            nachname="Fischer",
            created_at=_dt(2),
        )
        lisa = Customer(
            vorname="Lisa",
            nachname="Weber",
            telefon="0151-22334455",
            created_at=_dt(6),
        )
        additional_customers = [
            Customer(vorname="Nina", nachname="Schuster", email="nina@example.com"),
            Customer(vorname="Markus", nachname="Lang", telefon="0151-33445566"),
            Customer(vorname="Petra", nachname="Keller", telefon="0176-66778899"),
            Customer(vorname="Thomas", nachname="Vogel", email="thomas@example.com"),
            Customer(vorname="Anna", nachname="Hartmann", telefon="0160-77889900"),
            Customer(vorname="Uwe", nachname="Berg", telefon="0152-88990011"),
        ]
        customers = [kurt, maria, peter, sabine, georg, lisa, *additional_customers]
        db.session.add_all(customers)
        db.session.flush()
        print(f"  Customers: {len(customers)} total")

        # ------------------------------------------------------------------
        # Repairs
        # ------------------------------------------------------------------
        def _rt(name: str) -> int | None:
            """Look up a repair_type setting ID by name."""
            s = Setting.query.filter_by(category="repair_type", name=name).first()
            return s.id if s else None

        r1 = Repair(
            customer_id=kurt.id,
            datum=date.today() - timedelta(days=14),
            repair_type_id=_rt("Elektro"),
            geraet_art="Staubsauger",
            defekt_besch="Saugt nicht mehr, Motor läuft aber",
            status="Repariert",
            user_id=hans.id,
            reparatur_dauer=45,
            reparatur_besch="Antriebsriemen gebrochen, ersetzt.",
            qr_token=_qr(),
            closed_at=_dt(10),
            handed_over_at=_dt(9),
            handed_over_by_id=hans.id,
        )
        r2 = Repair(
            customer_id=maria.id,
            datum=date.today() - timedelta(days=7),
            repair_type_id=_rt("Elektro"),
            geraet_art="Tischlampe",
            defekt_besch="Leuchtet nicht mehr",
            status="In Bearbeitung",
            user_id=erika.id,
            qr_token=_qr(),
        )
        r3 = Repair(
            customer_id=peter.id,
            datum=date.today() - timedelta(days=3),
            repair_type_id=_rt("PC"),
            geraet_art="Laptop",
            defekt_besch="Startet nicht, Akku defekt",
            status="Offen",
            qr_token=_qr(),
        )
        r4 = Repair(
            customer_id=sabine.id,
            datum=date.today() - timedelta(days=21),
            repair_type_id=_rt("Textil"),
            geraet_art="Nähmaschine",
            defekt_besch="Stich unregelmäßig, Faden reißt",
            status="Nicht Repariert",
            status_detail="Nicht moeglich",
            user_id=erika.id,
            reparatur_dauer=30,
            reparatur_besch="Ersatzteile für den Greifer sind nicht mehr verfügbar.",
            qr_token=_qr(),
            closed_at=_dt(20),
            disposed_at=_dt(19),
            disposed_by_id=erika.id,
        )
        r5 = Repair(
            customer_id=georg.id,
            datum=date.today(),
            repair_type_id=_rt("Audio"),
            geraet_art="Plattenspieler",
            defekt_besch="Dreht sich zu langsam",
            status="Offen",
            qr_token=_qr(),
        )
        r6 = Repair(
            customer_id=lisa.id,
            datum=date.today() - timedelta(days=5),
            repair_type_id=_rt("Elektro"),
            geraet_art="Wasserkocher",
            defekt_besch="Schaltet nicht ab, Temperatursensor defekt",
            status="Repariert",
            user_id=hans.id,
            reparatur_dauer=20,
            din_pruef=True,
            qr_token=_qr(),
            closed_at=_dt(4),
        )
        historical_specs = [
            (330, "Elektro", "Bügeleisen", "Heizt nur noch auf einer Seite", "Repariert", "handed"),
            (315, "Möbel", "Holzstuhl", "Sitzfläche wackelt", "Nicht Repariert", "disposed"),
            (300, "Fahrrad", "Damenrad", "Hinterrad schleift", "Repariert", "handed"),
            (285, "Audio", "Radiogerät", "Kein Empfang mehr", "Nicht Repariert", "handed"),
            (270, "Elektro", "Ventilator", "Läuft nur stotternd", "Repariert", "disposed"),
            (255, "Textil", "Jeans", "Naht an der Seite gerissen", "Repariert", "handed"),
            (240, "PC", "Mini-PC", "Kein Bild auf dem Monitor", "Repariert", "ready"),
            (
                225,
                "Spielzeug",
                "Holzeisenbahn",
                "Motor dreht nicht mehr",
                "Nicht Repariert",
                "handed",
            ),
            (210, "Elektro", "Toaster", "Brot wird einseitig gebräunt", "Repariert", "handed"),
            (
                195,
                "Telekom",
                "Schnurlostelefon",
                "Akku hält keine Ladung",
                "Nicht Repariert",
                "disposed",
            ),
            (180, "Fahrrad", "Kinderfahrrad", "Kette springt ab", "Repariert", "handed"),
            (
                165,
                "Audio",
                "Kassettenrekorder",
                "Band wird nicht ausgeworfen",
                "Repariert",
                "ready",
            ),
            (150, "Möbel", "Kleiner Tisch", "Tischbein ist locker", "Nicht Repariert", "handed"),
            (135, "Video", "DVD-Player", "Erkennt keine Disc", "In Bearbeitung", "active"),
            (120, "Elektro", "Mixer", "Motor startet nur kurz", "Repariert", "disposed"),
            (105, "Textil", "Winterjacke", "Reißverschluss klemmt", "Repariert", "handed"),
            (90, "PC", "Drucker", "Papier wird nicht eingezogen", "Nicht Repariert", "disposed"),
            (75, "Audio", "Verstärker", "Brummt nach dem Einschalten", "Offen", "active"),
            (60, "Fahrrad", "Hollandrad", "Bremse zieht ungleichmäßig", "In Bearbeitung", "active"),
            (48, "Elektro", "Kaffeemaschine", "Pumpe fördert kein Wasser", "Repariert", "handed"),
            (42, "Spielzeug", "Fernsteuerauto", "Fährt nur rückwärts", "Nicht Repariert", "handed"),
            (35, "Möbel", "Kommode", "Schubladenführung sitzt schief", "Repariert", "ready"),
            (28, "Telekom", "DECT-Basis", "Telefon registriert sich nicht", "Offen", "active"),
            (24, "Video", "Beamer", "Geht nach kurzer Zeit aus", "In Bearbeitung", "active"),
        ]
        helpers = [hans, erika]
        historical_repairs = []
        historical_outcomes = []
        weekly_counts = [2, 3, 2, 4, 1, 3, 2, 3]
        closed_statuses = {"Repariert", "Nicht Repariert"}
        event_days = [
            event_day
            for days_ago, *_template in historical_specs
            for event_day in (days_ago, max(1, days_ago - 7))
        ]
        for event_index, days_ago in enumerate(event_days):
            eligible_specs = (
                [spec for spec in historical_specs if spec[4] in closed_statuses]
                if days_ago > 45
                else historical_specs
            )
            for item_index in range(weekly_counts[event_index % len(weekly_counts)]):
                _, category, device, defect, status, outcome = eligible_specs[
                    (event_index * 2 + item_index) % len(eligible_specs)
                ]
                seed_index = len(historical_repairs)
                if status == "Nicht Repariert" and seed_index % 4 == 0:
                    status = "Repariert"
                helper = helpers[seed_index % len(helpers)] if status != "Offen" else None
                closed = status in closed_statuses
                if outcome == "disposed" and seed_index % 4 != 0:
                    outcome = "handed"
                if closed and days_ago > 60 and outcome == "ready":
                    outcome = "handed"
                handed_over_at = _dt(days_ago - 3) if outcome == "handed" else None
                disposed_at = _dt(days_ago - 3) if outcome == "disposed" else None
                repair = Repair(
                    customer_id=customers[seed_index % len(customers)].id,
                    datum=date.today() - timedelta(days=days_ago),
                    repair_type_id=_rt(category),
                    geraet_art=device,
                    defekt_besch=defect,
                    status=status,
                    status_detail="Nicht moeglich" if status == "Nicht Repariert" else None,
                    user_id=helper.id if helper else None,
                    reparatur_dauer=25 + (seed_index % 4) * 10 if status != "Offen" else 0,
                    reparatur_besch=(
                        "Diagnose abgeschlossen; Reparatur und Funktionstest dokumentiert."
                        if status == "Repariert"
                        else (
                            "Die Reparatur ist mit den verfügbaren Ersatzteilen nicht möglich."
                            if status == "Nicht Repariert"
                            else None
                        )
                    ),
                    qr_token=_qr(),
                    closed_at=_dt(days_ago - 2) if closed else None,
                    handed_over_at=handed_over_at,
                    handed_over_by_id=helper.id if handed_over_at else None,
                    disposed_at=disposed_at,
                    disposed_by_id=helper.id if disposed_at else None,
                )
                historical_repairs.append(repair)
                if outcome in {"handed", "disposed"}:
                    historical_outcomes.append(
                        (repair, helper, outcome, handed_over_at or disposed_at)
                    )

        db.session.add_all([r1, r2, r3, r4, r5, r6, *historical_repairs])
        db.session.flush()
        repair_ids = [r1.id, r2.id, r3.id, r4.id, r5.id, r6.id]
        repair_ids.extend(repair.id for repair in historical_repairs)
        print(f"  Repairs: {', '.join(str(repair_id) for repair_id in repair_ids)}")

        # ------------------------------------------------------------------
        # Repair logs
        # ------------------------------------------------------------------
        db.session.add_all(
            [
                RepairLog(
                    repair_id=r1.id,
                    user_id=hans.id,
                    reparatur_dauer=20,
                    created_at=_dt(14, 10),
                    reparatur_besch="Erstdiagnose: Riemen gebrochen. Ersatzteil bestellt.",
                ),
                RepairLog(
                    repair_id=r1.id,
                    user_id=hans.id,
                    reparatur_dauer=25,
                    created_at=_dt(7, 14),
                    reparatur_besch="Riemen eingebaut, Testlauf erfolgreich.",
                ),
                RepairLog(
                    repair_id=r2.id,
                    user_id=erika.id,
                    reparatur_dauer=15,
                    created_at=_dt(7, 11),
                    reparatur_besch="Schalter defekt, Ersatz in Beschaffung.",
                ),
                RepairLog(
                    repair_id=r4.id,
                    user_id=erika.id,
                    reparatur_dauer=30,
                    created_at=_dt(21, 10),
                    reparatur_besch="Greifer-Timing geprüft, Ersatzteile nicht mehr verfügbar.",
                ),
                RepairLog(
                    repair_id=r6.id,
                    user_id=hans.id,
                    reparatur_dauer=20,
                    created_at=_dt(5, 9),
                    reparatur_besch="Bimetallschalter getauscht, Funktion geprüft.",
                ),
                RepairLog(
                    repair_id=r1.id,
                    user_id=hans.id,
                    reparatur_dauer=0,
                    created_at=_dt(9, 14),
                    reparatur_besch="Gerät an den Kunden ausgehändigt",
                    log_type="handover_change",
                ),
                RepairLog(
                    repair_id=r4.id,
                    user_id=erika.id,
                    reparatur_dauer=0,
                    created_at=_dt(19, 14),
                    reparatur_besch="Gerät als entsorgt protokolliert",
                    log_type="disposal_change",
                ),
                *[
                    RepairLog(
                        repair_id=repair.id,
                        user_id=helper.id,
                        reparatur_dauer=0,
                        created_at=recorded_at,
                        reparatur_besch=(
                            "Gerät an den Kunden ausgehändigt"
                            if outcome == "handed"
                            else "Gerät als entsorgt protokolliert"
                        ),
                        log_type=("handover_change" if outcome == "handed" else "disposal_change"),
                    )
                    for repair, helper, outcome, recorded_at in historical_outcomes
                ],
            ]
        )
        print("  RepairLogs added.")

        # ------------------------------------------------------------------
        # VDE test (for r6 — the kettle, which had din_pruef=True)
        # ------------------------------------------------------------------
        db.session.add(
            VdeTest(
                repair_id=r6.id,
                prufer_user_id=hans.id,
                prufer=f"{hans.vorname} {hans.nachname}",
                pruefgeraet_name="Benning ST 750",
                pruefgeraet_serial="SN-2024-001",
                schutzklasse="Schutzklasse I",
                sichtpruefung_gehaeuse=True,
                sichtpruefung_kabel=True,
                sichtpruefung_stecker=True,
                sichtpruefung_zugentlastung=True,
                sichtpruefung_sicherheit=True,
                schutzleiter_pruefung=True,
                isolationspruefung=True,
                ableitstrom_pruefung=True,
                gesamtergebnis=True,
                bemerkungen="Gerät nach Reparatur vollständig geprüft und freigegeben.",
                created_at=_dt(5, 10),
            )
        )
        print("  VdeTest added.")

        # ------------------------------------------------------------------
        # Commit
        # ------------------------------------------------------------------
        db.session.commit()
        print("\nDone! Test accounts:")
        print("  admin / admin123    (admin)")
        print("  hans.mueller / test123")
        print("  erika.schmidt / test123")
        print("  Unlock PINs (development only):")
        print("    admin: 111111")
        print("    hans.mueller: 123456")
        print("    erika.schmidt: 222222")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    reset = "--reset" in sys.argv
    seed(reset=reset)
