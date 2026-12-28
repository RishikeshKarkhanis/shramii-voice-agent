import httpx

from frontend.config import (
    API_BASE_URL,
    REQUEST_TIMEOUT,
    SIMULATION_TIMEOUT,
)


class APIError(Exception):
    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        details=None,
    ):
        super().__init__(message)

        self.message = message
        self.status_code = status_code
        self.details = details


class APIClient:
    def __init__(self, base_url: str = API_BASE_URL):
        self.base_url = base_url.rstrip("/")

    def request(
        self,
        method: str,
        endpoint: str,
        payload: dict | None = None,
        timeout: int = REQUEST_TIMEOUT,
    ):
        url = f"{self.base_url}/{endpoint.lstrip('/')}"

        try:
            response = httpx.request(
                method=method,
                url=url,
                json=payload,
                timeout=timeout,
            )

        except httpx.TimeoutException as exc:
            raise APIError(
                "The request timed out. " "Check the backend before retrying."
            ) from exc

        except httpx.RequestError as exc:
            raise APIError(
                "Unable to connect to the backend. " "Make sure FastAPI is running."
            ) from exc

        try:
            data = response.json()

        except ValueError as exc:
            raise APIError(
                message="Invalid JSON response from the backend.",
                status_code=response.status_code,
                details=response.text,
            ) from exc

        if response.is_error:
            message = "Backend request failed."

            if isinstance(data, dict):
                errors = data.get("errors")

                message = (
                    data.get("message")
                    or data.get("detail")
                    or (
                        "; ".join(map(str, errors))
                        if isinstance(errors, list) and errors
                        else None
                    )
                    or message
                )

            if response.status_code == 409:
                diagnostic = f"{message} {data}"

                if (
                    "Unexpected scenario visit IDs" in diagnostic
                    or "Missing scenario visit IDs" in diagnostic
                ):
                    message = (
                        "The default simulation requires fresh mock "
                        "appointments for tomorrow. Existing appointments "
                        "may have already been processed or belong "
                        "to a previous date."
                    )

            elif response.status_code == 404:
                if message == "Backend request failed.":
                    message = "The requested record was not found."

            elif response.status_code == 429:
                message = (
                    "The service rate limit has been reached. "
                    "Please wait before trying again."
                )

            elif response.status_code == 503:
                if message == "Backend request failed.":
                    message = "One or more backend services " "are unavailable."

            raise APIError(
                message=str(message),
                status_code=response.status_code,
                details=data,
            )

        return data

    def get_health(self):
        return self.request(
            method="GET",
            endpoint="/health",
        )

    def get_service_health(self):
        return self.request(
            method="GET",
            endpoint="/health/services",
            timeout=45,
        )

    def get_tomorrow_visits(self):
        return self.request(
            method="GET",
            endpoint="/visits/tomorrow",
        )

    def run_batch_simulation(self):
        return self.request(
            method="POST",
            endpoint="/simulation/run",
            payload={
                "scenario_name": "default",
            },
            timeout=SIMULATION_TIMEOUT,
        )

    def run_customer_simulation(
        self,
        visit_id: int,
        call_responses: list[str | None],
        detail_responses: list[str],
        alternative_responses: list[str] | None = None,
    ):
        return self.request(
            method="POST",
            endpoint=f"/simulation/visit/{visit_id}",
            payload={
                "call_responses": call_responses,
                "detail_responses": detail_responses,
                "alternative_responses": (alternative_responses or []),
            },
            timeout=SIMULATION_TIMEOUT,
        )

    def get_schedule(self):
        return self.request(
            method="GET",
            endpoint="/schedule/tomorrow",
        )

    def get_handoffs(self):
        return self.request(
            method="GET",
            endpoint="/handoffs",
        )

    def get_logs(self, run_id: str):
        return self.request(
            method="GET",
            endpoint=f"/logs/{run_id}",
        )
