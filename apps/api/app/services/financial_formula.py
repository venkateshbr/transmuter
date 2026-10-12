"""Safe Decimal formula evaluation and dependency ordering.

This module has no database access; only the supported arithmetic AST is evaluated.
"""

from __future__ import annotations

import ast
import operator
from decimal import Decimal

_FORMULA_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
}


class FormulaValidationError(ValueError):
    pass


class FormulaDivideByZeroError(ZeroDivisionError):
    pass


class FormulaMissingInputError(FormulaValidationError):
    pass


class FinancialFormulaService:
    @staticmethod
    def _formula_identifiers(formula: str) -> set[str]:
        try:
            tree = ast.parse(formula, mode="eval")
        except SyntaxError as exc:
            raise FormulaValidationError("Formula expression is invalid") from exc
        return {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}

    @classmethod
    def _ordered_formula_definitions(cls, definitions: list[dict]) -> list[dict]:  # type: ignore[type-arg]
        definition_by_key = {str(row["key"]): row for row in definitions}
        formula_keys = set(definition_by_key)
        graph = {
            key: cls._formula_identifiers(str(row.get("formula") or "")) & formula_keys
            for key, row in definition_by_key.items()
        }
        ordered: list[dict] = []  # type: ignore[type-arg]
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(key: str) -> None:
            if key in visited:
                return
            if key in visiting:
                raise FormulaValidationError("Formula metric dependencies cannot contain cycles")
            visiting.add(key)
            for dependency in sorted(graph.get(key, set())):
                visit(dependency)
            visiting.remove(key)
            visited.add(key)
            ordered.append(definition_by_key[key])

        for row in definitions:
            visit(str(row["key"]))
        return ordered

    @classmethod
    def _validate_formula_expression(cls, formula: str, metric_keys: set[str]) -> None:
        referenced_keys = cls._formula_identifiers(formula)
        unknown = sorted(referenced_keys - metric_keys)
        if unknown:
            raise FormulaValidationError(
                f"Formula references unknown metric keys: {', '.join(unknown)}"
            )
        cls._evaluate_formula(formula, {key: Decimal("1") for key in referenced_keys})

    @classmethod
    def _evaluate_formula(cls, formula: str, values: dict[str, Decimal]) -> Decimal:
        try:
            tree = ast.parse(formula, mode="eval")
        except SyntaxError as exc:
            raise FormulaValidationError("Formula expression is invalid") from exc
        return cls._evaluate_formula_node(tree.body, values)

    @classmethod
    def _evaluate_formula_node(cls, node: ast.AST, values: dict[str, Decimal]) -> Decimal:
        if isinstance(node, ast.BinOp):
            left = cls._evaluate_formula_node(node.left, values)
            right = cls._evaluate_formula_node(node.right, values)
            if isinstance(node.op, ast.Div):
                if right == Decimal("0"):
                    raise FormulaDivideByZeroError("Formula division by zero")
                return left / right
            operator_fn = _FORMULA_OPERATORS.get(type(node.op))
            if operator_fn is None:
                raise FormulaValidationError("Formula uses an unsupported operator")
            return operator_fn(left, right)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = cls._evaluate_formula_node(node.operand, values)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.Name):
            if node.id not in values:
                raise FormulaMissingInputError(f"Formula input {node.id} is unavailable")
            return values[node.id]
        if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
            return Decimal(str(node.value))
        raise FormulaValidationError("Formula uses unsupported syntax")
