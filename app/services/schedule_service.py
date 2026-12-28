from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text

from app.database.postgres import SessionLocal


class ScheduleService:

    @staticmethod
    def get_tomorrow_date() -> date:

        return datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)

    def get_schedule(self, schedule_date: date):

        query = text("""
            SELECT *
            FROM public.schedule_details
            WHERE slot_date = :schedule_date
              AND allocation_status = 'active'
            ORDER BY technician_name, start_time
        """)

        with SessionLocal() as session:

            rows = (
                session.execute(query, {"schedule_date": schedule_date})
                .mappings()
                .all()
            )

            return [dict(row) for row in rows]

    def get_tomorrow_schedule(self):

        return self.get_schedule(self.get_tomorrow_date())

    def get_grouped_schedule(self, schedule_date: date):

        schedule = self.get_schedule(schedule_date)

        technicians = {}

        for appointment in schedule:

            technician_id = appointment["technician_id"]

            if technician_id not in technicians:

                technicians[technician_id] = {
                    "technician_id": technician_id,
                    "technician_name": appointment["technician_name"],
                    "specialization": appointment["specialization"],
                    "appointments": [],
                }

            technicians[technician_id]["appointments"].append(appointment)

        return {
            "schedule_date": schedule_date,
            "total_appointments": len(schedule),
            "total_technicians": len(technicians),
            "technicians": list(technicians.values()),
        }
