from dataclasses import dataclass


@dataclass
class DbError(Exception):
    code: int
    message: str
