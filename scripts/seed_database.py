import argparse
import json

from datetime import datetime, timedelta, time
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import select, func, text

from app.database.postgres import SessionLocal

from app.database.models import (
    Customer,
    Technician,
    TechnicianSlot,
    Visit,
    WaitingList,
    CallResponse,
    FinalSchedule,
)

BASE_DIR = Path(__file__).resolve().parent.parent
SEED_FILE = BASE_DIR / "data" / "seed_data.json"
TIMEZONE = ZoneInfo("Asia/Kolkata")


# ==========================================
# UTILITY FUNCTIONS
# ==========================================


def get_tomorrow():
    return datetime.now(TIMEZONE).date() + timedelta(days=1)


def parse_time(value):
    return time.fromisoformat(value) if value else None


def load_seed_data():
    with open(SEED_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


# ==========================================
# DATABASE VALIDATION
# ==========================================


def database_has_data(session):

    models = [
        Customer,
        Technician,
        TechnicianSlot,
        Visit,
        WaitingList,
        CallResponse,
        FinalSchedule,
    ]

    for model in models:

        count = session.scalar(select(func.count()).select_from(model))

        if count > 0:
            return True

    return False


# ==========================================
# RESET DATABASE
# ==========================================


def reset_database(session):

    session.execute(text("""
            TRUNCATE TABLE
                public.call_responses,
                public.final_schedule,
                public.waiting_list,
                public.visits,
                public.technician_slots,
                public.customers,
                public.technicians
            RESTART IDENTITY;
        """))

    print("Existing PostgreSQL records cleared.")


# ==========================================
# 1. SEED CUSTOMERS
# ==========================================


def seed_customers(session, data):

    for item in data["customers"]:

        customer = Customer(
            id=item["id"],
            name=item["name"],
            phone=item["phone"],
            address=item["address"],
            landmark=item.get("landmark"),
            do_not_call=False,
        )

        session.add(customer)

    session.flush()

    print(f"Customers inserted: {len(data['customers'])}")


# ==========================================
# 2. SEED TECHNICIANS
# ==========================================


def seed_technicians(session, data):

    for item in data["technicians"]:

        technician = Technician(
            id=item["id"],
            name=item["name"],
            phone=item["phone"],
            specialization=item["specialization"],
            is_active=item.get("is_active", True),
        )

        session.add(technician)

    session.flush()

    print(f"Technicians inserted: {len(data['technicians'])}")


# ==========================================
# 3. GENERATE TECHNICIAN SLOTS
# ==========================================


def seed_technician_slots(session, data, tomorrow):

    config = data["slot_config"]

    unavailable_slots = {
        (item["technician_id"], parse_time(item["start_time"]))
        for item in config["unavailable_slots"]
    }

    slot_map = {}

    available_count = 0
    unavailable_count = 0

    if config["duration_minutes"] != 60:
        raise ValueError("Database requires 60-minute slots.")

    for technician in data["technicians"]:

        technician_id = technician["id"]

        for hour in range(config["start_hour"], config["end_hour"]):

            start_time = time(hour, 0)
            end_time = time(hour + 1, 0)

            is_available = (technician_id, start_time) not in unavailable_slots

            slot = TechnicianSlot(
                technician_id=technician_id,
                slot_date=tomorrow,
                start_time=start_time,
                end_time=end_time,
                is_available=is_available,
            )

            session.add(slot)

            slot_map[(technician_id, start_time)] = slot

            if is_available:
                available_count += 1
            else:
                unavailable_count += 1

    session.flush()

    print(f"Technician slots generated: {len(slot_map)}")
    print(f"Working slots: {available_count}")
    print(f"Unavailable slots: {unavailable_count}")

    return slot_map


# ==========================================
# 4. SEED VISITS AND INITIAL ALLOCATIONS
# ==========================================


def seed_visits(session, data, tomorrow, slot_map):

    for item in data["visits"]:

        preferred_time = parse_time(item["preferred_time"])

        visit = Visit(
            id=item["id"],
            customer_id=item["customer_id"],
            appliance=item["appliance"],
            problem=item.get("problem"),
            visit_date=tomorrow,
            preferred_time=preferred_time,
            status="booked",
        )

        session.add(visit)
        session.flush()

        slot_key = (item["technician_id"], preferred_time)

        slot = slot_map.get(slot_key)

        if slot is None:

            raise ValueError(f"No slot found for visit {visit.id}")

        if not slot.is_available:

            raise ValueError(f"Unavailable slot assigned to visit {visit.id}")

        allocation = FinalSchedule(
            visit_id=visit.id,
            slot_id=slot.id,
            status="active",
            reason="Original booking from mock dataset",
            run_id="INITIAL-SEED",
        )

        session.add(allocation)

    session.flush()

    print(f"Visits inserted: {len(data['visits'])}")
    print(f"Initial allocations: {len(data['visits'])}")


# ==========================================
# 5. SEED WAITING LIST
# ==========================================


def seed_waiting_list(session, data, tomorrow):

    base_time = datetime.now(TIMEZONE)

    for index, item in enumerate(data["waiting_list"]):

        waiting_entry = WaitingList(
            id=item["id"],
            customer_id=item["customer_id"],
            appliance=item["appliance"],
            problem=item.get("problem"),
            preferred_date=tomorrow,
            preferred_time=parse_time(item.get("preferred_time")),
            status="waiting",
            created_at=base_time + timedelta(seconds=index),
        )

        session.add(waiting_entry)

    session.flush()

    print(f"Waiting-list entries: " f"{len(data['waiting_list'])}")


# ==========================================
# 6. SYNCHRONIZE IDENTITY SEQUENCES
# ==========================================


def synchronize_sequences(session):

    tables = ["customers", "technicians", "visits", "waiting_list"]

    for table in tables:

        session.execute(text(f"""
                SELECT setval(
                    pg_get_serial_sequence(
                        'public.{table}', 'id'
                    ),
                    COALESCE(
                        (SELECT MAX(id) FROM public.{table}),
                        1
                    ),
                    EXISTS (
                        SELECT 1 FROM public.{table}
                    )
                );
            """))

    print("Identity sequences synchronized.")


# ==========================================
# MAIN SEEDING FUNCTION
# ==========================================


def seed_database(reset=False):

    data = load_seed_data()
    tomorrow = get_tomorrow()

    print("=" * 50)
    print("SHRAMII DATABASE SEEDER")
    print("=" * 50)
    print(f"Appointment date: {tomorrow}")
    print()

    with SessionLocal() as session:

        try:

            with session.begin():

                if database_has_data(session):

                    if not reset:

                        print("Database already contains records.")
                        print("Use --reset to reseed mock data.")

                        return

                    reset_database(session)

                seed_customers(session, data)

                seed_technicians(session, data)

                slot_map = seed_technician_slots(session, data, tomorrow)

                seed_visits(session, data, tomorrow, slot_map)

                seed_waiting_list(session, data, tomorrow)

                synchronize_sequences(session)

            print()
            print("=" * 50)
            print("DATABASE SEEDED SUCCESSFULLY")
            print("=" * 50)

        except Exception as error:

            session.rollback()

            print(f"Seeding failed: {error}")
            print("Database transaction rolled back.")

            raise


# ==========================================
# CLI ENTRY POINT
# ==========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser(description="Seed Shramii mock database")

    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing PostgreSQL data and reseed",
    )

    args = parser.parse_args()

    seed_database(reset=args.reset)
