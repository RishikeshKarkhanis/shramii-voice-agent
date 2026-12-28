from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Customer


class CustomerRepository:

    def __init__(self, session: Session):

        self.session = session

    def get_by_id(self, customer_id: int) -> Customer | None:

        return self.session.get(Customer, customer_id)

    def get_by_phone(self, phone: str) -> Customer | None:

        statement = select(Customer).where(Customer.phone == phone)

        return self.session.scalar(statement)

    def get_all(self) -> list[Customer]:

        statement = select(Customer).order_by(Customer.id)

        return list(self.session.scalars(statement).all())

    def set_do_not_call(self, customer_id: int, value: bool = True) -> Customer:

        customer = self.get_by_id(customer_id)

        if customer is None:

            raise ValueError(f"Customer {customer_id} not found")

        customer.do_not_call = value

        self.session.flush()

        return customer

    def is_opted_out(self, customer_id: int) -> bool:

        customer = self.get_by_id(customer_id)

        if customer is None:

            raise ValueError(f"Customer {customer_id} not found")

        return customer.do_not_call
