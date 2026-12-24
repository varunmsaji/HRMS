import type { PolicyTemplate } from "@/components/policy/policy-kind-config";
import { REGULARIZATION_TYPES } from "@/lib/regularization-policy/types";
import {
  EMPTY_REGULARIZATION_POLICY_VERSION_FORM_VALUES as BASE,
  type RegularizationPolicyVersionFormValues,
} from "@/lib/regularization-policy/validate-regularization-policy";

const ALL_TYPES = [...REGULARIZATION_TYPES];

/** The corrections most teams need day to day. Excess break is left out on purpose: it is easy to
 * add, and easier to regret allowing by default. */
const RECOMMENDED_TYPES = [
  "MISSING_PUNCH",
  "WRONG_PUNCH",
  "WRONG_SHIFT",
  "WFH",
  "ON_DUTY",
  "FULL_DAY",
];

/** The rules behind the "Recommended" template and the one-click "Use recommended setup". */
export const RECOMMENDED_REGULARIZATION_VALUES: RegularizationPolicyVersionFormValues = {
  ...BASE,
  allowEmployeeRequest: true,
  allowManagerRequest: true,
  allowHrRequest: true,
  maxBackdatedDays: "7",
  maxRequestsPerMonth: "",
  reasonRequired: true,
  attachmentRequired: false,
  approvalChain: "MANAGER",
  autoApproveWithinMinutes: "",
  blockedWhenLocked: true,
  allowedTypes: RECOMMENDED_TYPES,
};

export const RECOMMENDED_REGULARIZATION_NAME = "Standard correction policy";

export const REGULARIZATION_POLICY_TEMPLATES: PolicyTemplate<RegularizationPolicyVersionFormValues>[] =
  [
    {
      key: "recommended",
      label: "Recommended",
      description:
        "A sensible start: employees, managers and HR can ask for the everyday corrections, up to 7 days back, with a reason. The manager approves. Closed periods stay locked.",
      defaultName: RECOMMENDED_REGULARIZATION_NAME,
      values: RECOMMENDED_REGULARIZATION_VALUES,
    },
    {
      key: "manager",
      label: "Manager approves",
      description:
        "Everyone can ask for any kind of correction, with a reason. The manager approves. No limits.",
      defaultName: "Manager approves corrections",
      values: { ...BASE, approvalChain: "MANAGER", allowedTypes: ALL_TYPES },
    },
    {
      key: "manager-hr",
      label: "Manager, then HR approve",
      description: "The same, but HR approves after the manager.",
      defaultName: "Manager and HR approve corrections",
      values: { ...BASE, approvalChain: "MANAGER_THEN_HR", allowedTypes: ALL_TYPES },
    },
    {
      key: "hr",
      label: "HR approves",
      description: "The same, but only HR approves.",
      defaultName: "HR approves corrections",
      values: { ...BASE, approvalChain: "HR", allowedTypes: ALL_TYPES },
    },
    {
      key: "blank",
      label: "Start from scratch",
      description: "Choose each kind of correction yourself.",
      defaultName: "",
      values: BASE,
    },
  ];
