"""Pure helpers. Each one is covered by a strict test so a single edit fails it."""

from __future__ import annotations


def is_positive(n: int) -> bool:
    return n > 0


def is_negative(n: int) -> bool:
    return n < 0


def is_adult(age: int) -> bool:
    return age >= 18


def is_child(age: int) -> bool:
    return age < 13


def is_senior(age: int) -> bool:
    return age >= 65


def at_most(n: int, limit: int) -> bool:
    return n <= limit


def at_least(n: int, limit: int) -> bool:
    return n >= limit


def values_equal(left: int, right: int) -> bool:
    return left == right


def values_differ(left: int, right: int) -> bool:
    return left != right


def has_items(items: list[object]) -> bool:
    return len(items) != 0


def is_freezing(celsius: int) -> bool:
    return celsius <= 0


def is_boiling(celsius: int) -> bool:
    return celsius >= 100


def first_n(items: list[object], n: int) -> list[object]:
    return items[:n]


def middle(items: list[int]) -> list[int]:
    return items[1:3]


def head(items: list[int]) -> list[int]:
    return items[:1]


def tail(items: list[int]) -> list[int]:
    return items[2:]


def first_fixed(items: list[int]) -> list[int]:
    return items[:4]


def count_up(n: int) -> list[int]:
    return list(range(n))


def count_fixed() -> list[int]:
    return list(range(3))


def count_from(start: int, stop: int) -> list[int]:
    return list(range(start, stop))


def safe_div(a: int, b: int) -> float | None:
    if b == 0:
        return None
    return a / b


def first_or_none(items: list[int]) -> int | None:
    if not items:
        return None
    return items[0]


def parse_positive(n: int) -> int:
    if n < 0:
        raise ValueError("negative")
    return n


def require_key(mapping: dict[str, int], key: str) -> int:
    if key not in mapping:
        raise KeyError(key)
    return mapping[key]


def repeat(text: str, times: int = 2) -> str:
    return text * times


def greet(name: str, excited: bool = False) -> str:
    if excited:
        return name + "!"
    return name


def pad(text: str, width: int = 4) -> str:
    if len(text) >= width:
        return text
    return text + ("0" * (width - len(text)))


def step_by(start: int, inc: int = 1) -> int:
    return start + inc


def both(left: bool, right: bool) -> bool:
    return left and right


def either(left: bool, right: bool) -> bool:
    return left or right


def in_bounds(n: int, low: int, high: int) -> bool:
    return n >= low and n <= high


def can_ship(is_open: bool, holiday: bool) -> bool:
    return is_open and not holiday


def subtract(a: int, b: int) -> int:
    return a - b


def balance_after(balance: int, debit: int) -> int:
    return subtract(balance, debit)


def divide(part: float, whole: float) -> float:
    return part / whole


def ratio(part: float, whole: float) -> float:
    return divide(part, whole)


def join_pair(left: str, right: str) -> str:
    return f"{left}-{right}"


def labeled(role: str, name: str) -> str:
    return join_pair(role, name)


def contains_prefix(text: str, prefix: str) -> bool:
    return text.startswith(prefix)


def has_prefix(text: str, prefix: str) -> bool:
    return contains_prefix(text, prefix)
