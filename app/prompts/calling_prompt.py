def get_initial_prompt(
    customer_name: str, appliance: str, appointment_time: str
) -> str:

    return (
        f"Hello {customer_name}, "
        f"this is Shramii Appliance Repair Services. "
        f"You have a {appliance} repair appointment "
        f"scheduled for tomorrow at {appointment_time}. "
        "Press 1 to confirm, "
        "press 2 to cancel, "
        "or press 3 to reschedule."
    )


CONFIRM_MESSAGE = (
    "Thank you for confirming your appointment. "
    "We would like to collect a few additional details."
)


CANCEL_MESSAGE = (
    "We have received your cancellation request. " "We will update your appointment."
)


RESCHEDULE_MESSAGE = (
    "Certainly. We will collect your preferred time "
    "and check technician availability."
)


INVALID_MESSAGE = (
    "Sorry, that was an invalid response. "
    "Please press 1 to confirm, "
    "2 to cancel, or 3 to reschedule."
)


NO_ANSWER_MESSAGE = (
    "Customer did not answer. " "Appointment confirmation remains pending."
)


OPT_OUT_MESSAGE = (
    "Understood. We will not contact you again " "through automated calls."
)


HANDOFF_MESSAGE = (
    "We were unable to understand your response. "
    "Your case will be forwarded to our support team."
)


SKIPPED_MESSAGE = (
    "Call skipped because the customer " "has opted out of automated calls."
)
