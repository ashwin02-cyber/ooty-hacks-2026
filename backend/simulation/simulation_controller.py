
from backend.simulation.grid_manager import GridManager
from backend.simulation.fire_engine import FireEngine
from backend.simulation.simulation_manager import SimulationManager


class SimulationController:

    def __init__(self):

        self.simulation_manager = SimulationManager()
        self.grid_manager = GridManager()
        self.fire_engine = FireEngine(self.grid_manager)

        self.simulation_id = None

    def create_simulation(self, simulation_id: str):

        if self.simulation_id is not None:
            raise ValueError("Controller already has a simulation")

        self.grid_manager.initialize_grid("unburned")

        state = self.simulation_manager.create_simulation(
            simulation_id
        )

        self.simulation_id = simulation_id

        return {
            "simulation_id": state.simulation_id,
            "status": "created",
            "grid": self.grid_manager.get_grid_summary()
        }

    def _get_state(self):

        if self.simulation_id is None:
            raise ValueError("Create a simulation first")

        state = self.simulation_manager.get_simulation(
            self.simulation_id
        )

        if state is None:
            raise ValueError("Simulation not found")

        return state

    def ignite_cell(self, row: int, col: int):

        state = self._get_state()

        if state.is_running or state.is_completed:
            raise ValueError(
                "Ignition is only allowed before simulation starts"
            )

        self.fire_engine.ignite_cell(row, col)

        return self.fire_engine.get_metrics()

    def start_simulation(self):

        self._get_state()

        state = self.simulation_manager.start_simulation(
            self.simulation_id
        )

        return {
            "simulation_id": state.simulation_id,
            "status": "running"
        }

    def advance_step(self):

        state = self._get_state()

        if not state.is_running:
            raise ValueError("Simulation is not running")

        fire_metrics = self.fire_engine.advance_step()

        simulation_state = (
            self.simulation_manager.advance_simulation(
                self.simulation_id
            )
        )

        return {
            "simulation_id": self.simulation_id,
            "current_step": simulation_state.current_step,
            "elapsed_minutes": simulation_state.elapsed_minutes,
            "is_completed": simulation_state.is_completed,
            "fire_metrics": fire_metrics
        }

    def pause_simulation(self):

        self._get_state()

        state = self.simulation_manager.pause_simulation(
            self.simulation_id
        )

        return {
            "simulation_id": state.simulation_id,
            "status": "paused"
        }

    def get_status(self):

        state = self._get_state()

        return {
            "simulation_id": state.simulation_id,
            "current_step": state.current_step,
            "elapsed_minutes": state.elapsed_minutes,
            "is_running": state.is_running,
            "is_completed": state.is_completed,
            "fire_metrics": self.fire_engine.get_metrics()
        }
