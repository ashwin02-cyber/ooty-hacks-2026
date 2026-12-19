
from dataclasses import dataclass
from datetime import datetime

from backend.config.settings import SIMULATION_INTERVAL_MINUTES, MAX_SIMULATION_STEPS


@dataclass
class SimulationState:
    simulation_id: str
    current_step: int = 0
    elapsed_minutes: int = 0
    is_running: bool = False
    is_completed: bool = False
    created_at: str = ""


class SimulationManager:

    def __init__(self):
        self.simulations = {}

    def create_simulation(self, simulation_id: str):
        if simulation_id in self.simulations:
            raise ValueError("Simulation ID already exists")

        state = SimulationState(
            simulation_id=simulation_id,
            created_at=datetime.now().isoformat()
        )

        self.simulations[simulation_id] = state
        return state

    def get_simulation(self, simulation_id: str):
        return self.simulations.get(simulation_id)

    def start_simulation(self, simulation_id: str):
        state = self.get_simulation(simulation_id)

        if state is None:
            raise ValueError("Simulation not found")

        if state.is_completed:
            raise ValueError("Simulation already completed")

        state.is_running = True
        return state

    def advance_simulation(self, simulation_id: str):
        state = self.get_simulation(simulation_id)

        if state is None:
            raise ValueError("Simulation not found")

        if not state.is_running:
            raise ValueError("Simulation is not running")

        if state.is_completed:
            raise ValueError("Simulation already completed")

        state.current_step += 1
        state.elapsed_minutes += SIMULATION_INTERVAL_MINUTES

        if state.current_step >= MAX_SIMULATION_STEPS:
            state.is_running = False
            state.is_completed = True

        return state

    def pause_simulation(self, simulation_id: str):
        state = self.get_simulation(simulation_id)

        if state is None:
            raise ValueError("Simulation not found")

        state.is_running = False
        return state
