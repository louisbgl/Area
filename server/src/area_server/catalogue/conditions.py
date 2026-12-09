from dataclasses import dataclass
from typing import assert_never

from area_server.catalogue.schemas import ConditionOperator


@dataclass(frozen=True)
class Comparison:
    operator: ConditionOperator

    def evaluate(self, left: str, right: str) -> bool:
        match self.operator:
            case "equals":
                return left == right
            case "not_equals":
                return left != right
            case "contains":
                return right in left
            case "not_contains":
                return right not in left
            case _:
                return assert_never(self.operator)
