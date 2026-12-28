import json

from pathlib import Path

from app.schemas.simulation import SimulationScenario

BASE_DIR = Path(__file__).resolve().parents[2]


class ScenarioService:

    DEFAULT_SCENARIO_PATH = BASE_DIR / "data" / "scenarios.json"

    def load(self, path=None) -> SimulationScenario:

        scenario_path = Path(path) if path is not None else self.DEFAULT_SCENARIO_PATH

        if not scenario_path.exists():

            raise FileNotFoundError(f"Scenario file not found: {scenario_path}")

        with scenario_path.open("r", encoding="utf-8") as file:

            data = json.load(file)

        scenario = SimulationScenario.model_validate(data)

        self.validate(scenario)

        return scenario

    @staticmethod
    def validate(scenario: SimulationScenario):

        visit_ids = [visit.visit_id for visit in scenario.visits]

        if len(visit_ids) != len(set(visit_ids)):

            raise ValueError("Duplicate visit IDs in simulation scenario")

        waiting_ids = [item.waiting_list_id for item in scenario.waiting_list_responses]

        if len(waiting_ids) != len(set(waiting_ids)):

            raise ValueError("Duplicate waiting list IDs in simulation scenario")

        if not scenario.visits:

            raise ValueError("Simulation scenario contains no visits")
