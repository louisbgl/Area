from dataclasses import dataclass
from typing import assert_never

from area_server.catalogue.schemas import ConditionOperator


@dataclass(frozen=True)
class Comparison:
    operator: ConditionOperator

    def evaluate(self, left: str, right: str) -> bool:
        if self.operator == "equals":
            return left == right
        if self.operator == "not_equals":
            return left != right
        if self.operator == "contains":
            return right in left
        if self.operator == "not_contains":
            return right not in left
        return assert_never(self.operator)
