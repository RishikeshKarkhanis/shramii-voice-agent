from datetime import date, time, datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    Boolean,
    Date,
    Time,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    Index,
    Identity,
    FetchedValue,
    text,
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.postgres import Base

# ==========================================
# 1. CUSTOMER
# ==========================================


class Customer(Base):

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)

    name: Mapped[str] = mapped_column(String(100), nullable=False)

    phone: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)

    address: Mapped[str] = mapped_column(Text, nullable=False)

    landmark: Mapped[str | None] = mapped_column(String(255), nullable=True)

    do_not_call: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )

    # Relationships

    visits: Mapped[list["Visit"]] = relationship(back_populates="customer")

    waiting_entries: Mapped[list["WaitingList"]] = relationship(
        back_populates="customer"
    )


# ==========================================
# 2. TECHNICIAN
# ==========================================


class Technician(Base):

    __tablename__ = "technicians"

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)

    name: Mapped[str] = mapped_column(String(100), nullable=False)

    phone: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)

    specialization: Mapped[str] = mapped_column(String(100), nullable=False)

    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )

    # Relationships

    slots: Mapped[list["TechnicianSlot"]] = relationship(back_populates="technician")


# ==========================================
# 3. VISIT
# ==========================================


class Visit(Base):

    __tablename__ = "visits"

    __table_args__ = (
        CheckConstraint(
            "status IN ('booked', 'confirmed', "
            "'cancelled', 'rescheduled', "
            "'pending', 'human_handoff')"
        ),
        Index("idx_visits_customer", "customer_id"),
        Index("idx_visits_date_status", "visit_date", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False
    )

    appliance: Mapped[str] = mapped_column(String(100), nullable=False)

    problem: Mapped[str | None] = mapped_column(Text, nullable=True)

    visit_date: Mapped[date] = mapped_column(Date, nullable=False)

    preferred_time: Mapped[time | None] = mapped_column(Time, nullable=True)

    status: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=text("'booked'")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        server_onupdate=FetchedValue(),
        nullable=False,
    )

    # Relationships

    customer: Mapped["Customer"] = relationship(back_populates="visits")

    call_responses: Mapped[list["CallResponse"]] = relationship(back_populates="visit")

    schedule_entries: Mapped[list["FinalSchedule"]] = relationship(
        back_populates="visit"
    )

    waiting_entry: Mapped["WaitingList | None"] = relationship(
        back_populates="allocated_visit", uselist=False
    )


# ==========================================
# 4. TECHNICIAN SLOT
# ==========================================


class TechnicianSlot(Base):

    __tablename__ = "technician_slots"

    __table_args__ = (
        UniqueConstraint(
            "technician_id", "slot_date", "start_time", name="uq_technician_slot"
        ),
        CheckConstraint(
            "end_time > start_time AND " "end_time - start_time = INTERVAL '1 hour'",
            name="chk_slot_duration",
        ),
        CheckConstraint(
            "EXTRACT(MINUTE FROM start_time) = 0 AND "
            "EXTRACT(SECOND FROM start_time) = 0",
            name="chk_slot_alignment",
        ),
        CheckConstraint(
            "start_time >= TIME '09:00' AND " "end_time <= TIME '18:00'",
            name="chk_working_hours",
        ),
        Index("idx_slots_date_availability", "slot_date", "is_available"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)

    technician_id: Mapped[int] = mapped_column(
        ForeignKey("technicians.id", ondelete="RESTRICT"), nullable=False
    )

    slot_date: Mapped[date] = mapped_column(Date, nullable=False)

    start_time: Mapped[time] = mapped_column(Time, nullable=False)

    end_time: Mapped[time] = mapped_column(Time, nullable=False)

    is_available: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )

    # Relationships

    technician: Mapped["Technician"] = relationship(back_populates="slots")

    schedule_entries: Mapped[list["FinalSchedule"]] = relationship(
        back_populates="slot"
    )


# ==========================================
# 5. WAITING LIST
# ==========================================


class WaitingList(Base):

    __tablename__ = "waiting_list"

    __table_args__ = (
        CheckConstraint("status IN ('waiting', 'allocated', " "'declined', 'removed')"),
        CheckConstraint(
            "(status = 'allocated' AND "
            "allocated_visit_id IS NOT NULL) OR "
            "(status <> 'allocated' AND "
            "allocated_visit_id IS NULL)",
            name="chk_waiting_allocation",
        ),
        Index("idx_waiting_list_customer", "customer_id"),
        Index("idx_waiting_list_fifo", "preferred_date", "status", "created_at", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False
    )

    allocated_visit_id: Mapped[int | None] = mapped_column(
        ForeignKey("visits.id", ondelete="RESTRICT"), unique=True, nullable=True
    )

    appliance: Mapped[str] = mapped_column(String(100), nullable=False)

    problem: Mapped[str | None] = mapped_column(Text, nullable=True)

    preferred_date: Mapped[date] = mapped_column(Date, nullable=False)

    preferred_time: Mapped[time | None] = mapped_column(Time, nullable=True)

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'waiting'")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )

    # Relationships

    customer: Mapped["Customer"] = relationship(back_populates="waiting_entries")

    allocated_visit: Mapped["Visit | None"] = relationship(
        back_populates="waiting_entry"
    )


# ==========================================
# 6. CALL RESPONSE
# ==========================================


class CallResponse(Base):

    __tablename__ = "call_responses"

    __table_args__ = (
        CheckConstraint("attempt_number > 0"),
        CheckConstraint(
            "intent IN ('confirm', 'cancel', "
            "'reschedule', 'no_answer', 'invalid', "
            "'opt_out', 'unknown')"
        ),
        CheckConstraint(
            "call_status IN ('answered', 'no_answer', "
            "'invalid', 'failed', 'opted_out')"
        ),
        UniqueConstraint(
            "run_id", "visit_id", "attempt_number", name="uq_call_attempt"
        ),
        Index("idx_call_responses_visit", "visit_id"),
        Index("idx_call_responses_run", "run_id"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)

    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id", ondelete="RESTRICT"), nullable=False
    )

    run_id: Mapped[str] = mapped_column(String(100), nullable=False)

    attempt_number: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )

    raw_response: Mapped[str | None] = mapped_column(Text, nullable=True)

    intent: Mapped[str] = mapped_column(String(30), nullable=False)

    call_status: Mapped[str] = mapped_column(String(30), nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )

    # Relationships

    visit: Mapped["Visit"] = relationship(back_populates="call_responses")


# ==========================================
# 7. FINAL SCHEDULE
# ==========================================


class FinalSchedule(Base):

    __tablename__ = "final_schedule"

    __table_args__ = (
        CheckConstraint("status IN ('active', 'released')"),
        Index(
            "uq_active_slot",
            "slot_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "uq_active_visit",
            "visit_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index("idx_schedule_visit", "visit_id"),
        Index("idx_schedule_slot", "slot_id"),
        Index("idx_schedule_run", "run_id"),
    )

    id: Mapped[int] = mapped_column(Integer, Identity(), primary_key=True)

    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id", ondelete="RESTRICT"), nullable=False
    )

    slot_id: Mapped[int] = mapped_column(
        ForeignKey("technician_slots.id", ondelete="RESTRICT"), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'active'")
    )

    reason: Mapped[str] = mapped_column(Text, nullable=False)

    run_id: Mapped[str | None] = mapped_column(String(100), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        server_onupdate=FetchedValue(),
        nullable=False,
    )

    # Relationships

    visit: Mapped["Visit"] = relationship(back_populates="schedule_entries")

    slot: Mapped["TechnicianSlot"] = relationship(back_populates="schedule_entries")
