import pytest

from hrms.modules.employee.id_sequence import (
    DEFAULT_SEQUENCE,
    EmployeeIdSequence,
    sequence_continuing_from,
)


@pytest.mark.parametrize(
    ("code", "next_code"),
    [
        ("SS-0450", "SS-0451"),
        ("SS-99", "SS-100"),
        ("1001", "1002"),
        ("SS/2026/009", "SS/2026/010"),
        ("EMP-0450", "EMP-0451"),
        ("CEO1", "CEO2"),
        ("ABCDEFGHIJ1", "ABCDEFGHIJ2"),
    ],
)
def test_counts_on_from_the_number_at_the_end(code: str, next_code: str) -> None:
    sequence = sequence_continuing_from(code, DEFAULT_SEQUENCE)
    assert sequence is not None
    assert sequence.code(sequence.current_number) == code
    assert sequence.code(sequence.current_number + 1) == next_code


@pytest.mark.parametrize("code", ["RAVI", "SS-1A", "SS-1234567890", "ABCDEFGHIJK1"])
def test_ids_there_is_no_next_number_after(code: str) -> None:
    assert sequence_continuing_from(code, DEFAULT_SEQUENCE) is None


def test_keeps_a_prefix_that_itself_ends_in_a_digit() -> None:
    current = EmployeeIdSequence(prefix="SS26", current_number=4, padding=3)
    assert sequence_continuing_from("SS26050", current) == EmployeeIdSequence(
        prefix="SS26", current_number=50, padding=3
    )
