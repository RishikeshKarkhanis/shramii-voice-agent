from pydantic import BaseModel, Field


class AuditResult(BaseModel):
    run_id: str
    decision_logs_saved: int = 0
    waiting_list_logs_saved: int = 0
    handoffs_saved: int = 0
    errors: list[str] = Field(default_factory=list)

    @property
    def success(self) -> bool:
        return not self.errors
