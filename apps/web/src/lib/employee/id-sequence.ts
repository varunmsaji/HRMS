/** How new employees are numbered (`/employees/id-sequence`). The server works out every preview,
 * because only it knows which IDs are already taken. */

export interface EmployeeIdSequence {
  prefix: string;
  /** Text: its leading zeros say how many digits to use. */
  next_number: string;
  /** The IDs the next few employees will get. */
  next_codes: string[];
}

/** What giving a new employee a particular ID means for whoever is added after them. */
export interface EmployeeIdCheck {
  employee_code: string;
  in_use: boolean;
  next_code: string;
  /** Null when there is no next number after this ID. */
  next_code_if_continued: string | null;
}

export const EMPLOYEE_ID_MAX_LENGTH = 30;
export const EMPLOYEE_ID_PREFIX_MAX_LENGTH = 10;
export const EMPLOYEE_ID_NUMBER_MAX_LENGTH = 9;

export const INVALID_EMPLOYEE_ID_MESSAGE =
  "Start with a letter or number. You can use letters, numbers, spaces and - _ . /";

/** Mirrors the API's `EmployeeCode`. */
export function isValidEmployeeId(code: string): boolean {
  return code.length <= EMPLOYEE_ID_MAX_LENGTH && /^[A-Za-z0-9][A-Za-z0-9 ._/-]*$/.test(code);
}

export function employeeIdTakenMessage(code: string): string {
  return `${code} is already used by another employee, or was used by a deleted one.`;
}

export function validateIdFormat(prefix: string, nextNumber: string): { prefix?: string; nextNumber?: string } {
  const errors: { prefix?: string; nextNumber?: string } = {};
  if (prefix && !isValidEmployeeId(prefix)) errors.prefix = INVALID_EMPLOYEE_ID_MESSAGE;
  if (!nextNumber) errors.nextNumber = "Enter the number to start from.";
  else if (!/^[0-9]+$/.test(nextNumber)) errors.nextNumber = "Use digits only.";
  return errors;
}
