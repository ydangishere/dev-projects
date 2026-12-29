// SPDX-FileCopyrightText: Copyright Orangebot, Inc. and Medplum contributors
// SPDX-License-Identifier: Apache-2.0
//
// Adapted from medplum/medplum-provider src/utils/encounter.ts (5.3.1, commit b2664ea).
// Changes: scheduling slots, PlanDefinition and billing removed; appointment reason, type and
// priority added; status history recorded so waiting time can be calculated; patches always
// start from the latest version of the encounter.
import type { MedplumClient, PatchOperation, WithId } from '@medplum/core';
import { createReference } from '@medplum/core';
import type { Appointment, Encounter, Patient, Practitioner, Reference } from '@medplum/fhirtypes';

export async function createAppointment(
  medplum: MedplumClient, start: Date, end: Date, patient: WithId<Patient>, practitioner: WithId<Practitioner>, reason: string
): Promise<WithId<Appointment>> {
  return medplum.createResource<Appointment>({
    resourceType: 'Appointment',
    status: 'booked',
    start: start.toISOString(),
    end: end.toISOString(),
    description: reason,
    participant: [
      { actor: createReference(patient), status: 'accepted' },
      { actor: createReference(practitioner), status: 'accepted' },
    ],
  });
}

export async function createEncounter(
  medplum: MedplumClient, patient: Reference<Patient>, appointment: WithId<Appointment>, practitioner: WithId<Practitioner>
): Promise<WithId<Encounter>> {
  return medplum.createResource<Encounter>({
    resourceType: 'Encounter',
    status: 'planned',
    statusHistory: [],
    class: { system: 'http://terminology.hl7.org/CodeSystem/v3-ActCode', code: 'AMB', display: 'ambulatory' },
    reasonCode: appointment.description ? [{ text: appointment.description }] : undefined,
    subject: patient,
    appointment: [createReference(appointment)],
    participant: [{ individual: createReference(practitioner) }],
  });
}

const APPOINTMENT_STATUS_BY_ENCOUNTER_STATUS: Partial<Record<NonNullable<Encounter['status']>, Appointment['status']>> = {
  cancelled: 'cancelled',
  finished: 'fulfilled',
  'in-progress': 'checked-in',
  arrived: 'arrived',
};

export async function updateEncounterStatus(
  medplum: MedplumClient, encounterId: string, appointmentId: string | undefined, newStatus: NonNullable<Encounter['status']>
): Promise<WithId<Encounter>> {
  const encounter = await medplum.readResource('Encounter', encounterId, { cache: 'no-cache' });
  const now = new Date().toISOString();
  const period = { ...encounter.period };
  if (newStatus === 'in-progress') period.start ??= now;
  if (newStatus === 'finished') period.end ??= now;
  const ops: PatchOperation[] = [
    { op: 'replace', path: '/status', value: newStatus },
    { op: 'add', path: '/statusHistory', value: [...(encounter.statusHistory ?? []), { status: newStatus, period: { start: now } }] },
  ];
  if (period.start || period.end) ops.push({ op: 'add', path: '/period', value: period });
  const updated = await medplum.patchResource('Encounter', encounterId, ops);
  const appointmentStatus = APPOINTMENT_STATUS_BY_ENCOUNTER_STATUS[newStatus];
  if (appointmentId && appointmentStatus) {
    await medplum.patchResource('Appointment', appointmentId, [{ op: 'replace', path: '/status', value: appointmentStatus }]);
  }
  return updated;
}
