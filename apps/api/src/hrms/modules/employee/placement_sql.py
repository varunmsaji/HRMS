"""The raw-SQL form of `EmployeeAssignmentRepository.placement_condition`, for read-only screens
that join an employee to their department, branch, designation or manager."""


def placement_join(employee_id: str, *, alias: str = "a", today: str = ":today") -> str:
    """A `LEFT JOIN LATERAL` giving the one assignment that says where a person is placed on
    `today`: the row covering that date, else their next one, else their last (someone who has
    left keeps showing where they worked). Joining on `effective_to IS NULL` instead shows a
    planned transfer before it happens and nothing at all for anyone serving notice.

    All three arguments are SQL fragments written by this codebase, never user input; the date
    itself is bound by the caller."""
    day = f"CAST({today} AS date)"
    return f"""LEFT JOIN LATERAL (
        SELECT pa.* FROM employee_assignment pa
        WHERE pa.employee_id = {employee_id} AND pa.deleted_at IS NULL
        ORDER BY coalesce(pa.effective_to < {day}, false),
                 CASE WHEN coalesce(pa.effective_to < {day}, false) THEN NULL
                      ELSE pa.effective_from END,
                 pa.effective_from DESC
        LIMIT 1
    ) {alias} ON true"""
