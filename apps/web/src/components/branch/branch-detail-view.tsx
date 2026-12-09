"use client";

import { Building, MapPin, Navigation } from "lucide-react";

import {
  AddressValue,
  CodeChip,
  DetailField,
  DetailGrid,
  DetailSection,
  DetailStrip,
  EmptyValue,
  LinkValue,
  RecordDatesSection,
  StatusBadge,
} from "@/components/common/detail-view";
import { useAuth } from "@/lib/auth/auth-context";
import type { Branch } from "@/lib/branch/types";
import { INDIA_STATE_CODES } from "@/lib/branch/validate-branch";
import { addressLines, distanceLabel, mapHref, timezoneLabel } from "@/lib/display/format";

export function BranchDetailView({
  branch,
  legalEntityName,
}: {
  branch: Branch;
  legalEntityName: string;
}) {
  const { user } = useAuth();
  const companyTz = user?.company_timezone ?? "Asia/Kolkata";
  const stateName = branch.state_code ? (INDIA_STATE_CODES[branch.state_code] ?? branch.state_code) : null;
  const lines = addressLines({
    line1: branch.address_line1,
    line2: branch.address_line2,
    city: branch.city,
    state: stateName,
    postalCode: branch.pincode,
  });
  const map = mapHref(branch.latitude, branch.longitude);
  const radius = distanceLabel(branch.geofence_radius_m);

  return (
    <div className="space-y-6">
      <DetailStrip>
        <StatusBadge active={branch.is_active} />
        {branch.code ? <CodeChip>{branch.code}</CodeChip> : null}
        {branch.city ? (
          <span className="inline-flex items-center gap-1.5">
            <MapPin className="size-4 text-foreground-muted" aria-hidden="true" />
            {branch.city}
          </span>
        ) : null}
      </DetailStrip>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <DetailSection icon={Building} title="Identity" description="Which company this branch belongs to.">
          <DetailGrid>
            <DetailField label="Company" value={legalEntityName} />
            <DetailField label="Branch name" value={branch.name} />
            <DetailField label="Branch code" value={branch.code} mono />
          </DetailGrid>
        </DetailSection>

        <DetailSection icon={MapPin} title="Location" description="Where this branch is.">
          <DetailGrid>
            <DetailField label="Address" className="sm:col-span-2">
              <AddressValue lines={lines} />
            </DetailField>
            <DetailField
              label="Timezone"
              value={timezoneLabel(branch.timezone || companyTz)}
              hint={branch.timezone ? branch.timezone : "Uses the company timezone"}
            />
            <DetailField label="State / union territory" value={stateName} />
          </DetailGrid>
        </DetailSection>

        <DetailSection
          icon={Navigation}
          title="Attendance geofence"
          description="Where employees at this branch are allowed to punch."
        >
          {map ? (
            <DetailGrid>
              <DetailField
                label="Punch radius"
                value={radius ? `Within ${radius} of the branch` : null}
                empty="No radius set"
              />
              <DetailField label="Location pin">
                <LinkValue href={map}>View on map</LinkValue>
              </DetailField>
              <DetailField label="Latitude" value={branch.latitude} mono />
              <DetailField label="Longitude" value={branch.longitude} mono />
            </DetailGrid>
          ) : (
            <p className="text-sm">
              <EmptyValue>No location pin set. Punches are not limited to this branch&apos;s location.</EmptyValue>
            </p>
          )}
        </DetailSection>

        <RecordDatesSection noun="branch" createdAt={branch.created_at} updatedAt={branch.updated_at} />
      </div>
    </div>
  );
}
