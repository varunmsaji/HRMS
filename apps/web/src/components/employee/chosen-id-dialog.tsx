"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { EmployeeIdCheck } from "@/lib/employee/id-sequence";

interface ChosenIdDialogProps {
  /** The ID typed instead of the suggested one; null while there is nothing to ask. */
  check: EmployeeIdCheck | null;
  onCancel: () => void;
  onConfirm: (continueFromIt: boolean) => void;
}

/** Warns that a new employee's ID is not the next in the sequence, and asks what that means for
 * the people added after them. Leaving the sequence alone is the default. */
export function ChosenIdDialog({ check, onCancel, onConfirm }: ChosenIdDialogProps) {
  return (
    <Dialog open={check !== null} onOpenChange={(open) => (!open ? onCancel() : null)}>
      <DialogContent>
        {/* Mounted only while open, so the choice starts from the default each time. */}
        {check ? <ChosenIdForm check={check} onCancel={onCancel} onConfirm={onConfirm} /> : null}
      </DialogContent>
    </Dialog>
  );
}

function ChosenIdForm({
  check,
  onCancel,
  onConfirm,
}: {
  check: EmployeeIdCheck;
  onCancel: () => void;
  onConfirm: (continueFromIt: boolean) => void;
}) {
  const [continueFromIt, setContinueFromIt] = useState(false);
  const { employee_code: code, next_code: next, next_code_if_continued: nextIfContinued } = check;
  const options = [
    { value: false, label: "Use for this employee only", result: `The next employee will get ${next}.` },
    { value: true, label: "Continue from this ID", result: `The next employee will get ${nextIfContinued}.` },
  ];

  return (
    <div className="space-y-4">
      <DialogHeader>
        <DialogTitle>{code} is not the next ID in your sequence</DialogTitle>
        <DialogDescription>
          {nextIfContinued
            ? "Choose how to number the employees you add after this one."
            : `It will be used for this employee only, and the next employee will get ${next}. New IDs can't continue from ${code}: that needs a number at the end and a short prefix.`}
        </DialogDescription>
      </DialogHeader>
      {nextIfContinued ? (
        <div role="radiogroup" aria-label="Employees added after this one" className="space-y-2">
          {options.map((option) => (
            <label
              key={option.label}
              className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-colors ${
                continueFromIt === option.value ? "border-primary bg-primary-subtle" : "border-border"
              }`}
            >
              <input
                type="radio"
                name="chosen-id-sequence"
                className="mt-1 accent-primary"
                checked={continueFromIt === option.value}
                onChange={() => setContinueFromIt(option.value)}
              />
              <span>
                <span className="block text-sm font-medium text-foreground">{option.label}</span>
                <span className="block text-sm text-foreground-secondary">{option.result}</span>
              </span>
            </label>
          ))}
        </div>
      ) : null}
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onCancel}>
          Go back
        </Button>
        <Button type="button" onClick={() => onConfirm(continueFromIt)}>
          Add employee
        </Button>
      </DialogFooter>
    </div>
  );
}
