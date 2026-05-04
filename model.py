from dataclasses import dataclass

@dataclass
class Exercise:
    name: str
    muscle_group: str
    sets: int
    reps: int
    weight: float

@dataclass
class Workout:
    id: int
    date: str
    exercises: list
    notes: str