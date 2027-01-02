"""How a company's employee IDs are numbered: a fixed prefix followed by a counting number.

`number_series` stores the last number used. Its `prefix` and `separator` columns are only ever
read joined together; anything saved here puts the whole prefix in `prefix`."""

import re
from dataclasses import dataclass

#: `number_series.prefix` is VARCHAR(10).
MAX_PREFIX_LENGTH = 10
#: Keeps the counter well inside `number_series.current_number`, an INTEGER.
MAX_NUMBER_DIGITS = 9

DEFAULT_PREFIX = "EMP"
DEFAULT_SEPARATOR = "-"
DEFAULT_PADDING = 4

_TRAILING_NUMBER = re.compile(r"^(.*?)([0-9]+)$")


@dataclass(frozen=True, slots=True)
class EmployeeIdSequence:
    prefix: str
    #: The last number used, so the next employee gets the one after it.
    current_number: int
    #: Numbers shorter than this are filled with leading zeros.
    padding: int

    def code(self, number: int) -> str:
        return f"{self.prefix}{self.digits(number)}"

    def digits(self, number: int) -> str:
        return f"{number:0{self.padding}d}"


DEFAULT_SEQUENCE = EmployeeIdSequence(
    prefix=f"{DEFAULT_PREFIX}{DEFAULT_SEPARATOR}", current_number=0, padding=DEFAULT_PADDING
)


def sequence_continuing_from(
    employee_code: str, current: EmployeeIdSequence
) -> EmployeeIdSequence | None:
    """The sequence whose last used ID is `employee_code`, or `None` if it cannot be counted on
    from. Keeps the current prefix when the ID already starts with it, so that `SS26` + `001`
    is not reread as `SS` + `26001`."""
    rest = employee_code.removeprefix(current.prefix)
    if rest != employee_code and re.fullmatch(r"[0-9]+", rest):
        prefix, digits = current.prefix, rest
    else:
        match = _TRAILING_NUMBER.match(employee_code)
        if match is None:
            return None
        prefix, digits = match.group(1), match.group(2)
    if len(prefix) > MAX_PREFIX_LENGTH or len(digits) > MAX_NUMBER_DIGITS:
        return None
    return EmployeeIdSequence(prefix=prefix, current_number=int(digits), padding=len(digits))
