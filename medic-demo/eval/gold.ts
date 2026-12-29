import type { Person } from '../src/data/seed';

/** Written by hand from the synthetic records before scoring. `facts` are what a doctor would expect to see for the visit reason. */
export interface Gold { patient: string; reason: string; facts: [label: string, pattern: RegExp][]; conflict?: [label: string, pattern: RegExp] }
export const gold: Gold[] = [
  { patient: 'linh', reason: 'Hypertension follow-up', facts: [['latest blood pressure', /138\/86/], ['first blood pressure', /158\/96/], ['dizziness', /dizz/i], ['HbA1c', /7\.6/], ['home readings', /135/]], conflict: ['metformin once or twice daily', /(?=.*twice)(?=.*once).*/is] },
  { patient: 'marcus', reason: 'Diabetes review', facts: [['latest HbA1c', /7\.2/], ['first HbA1c', /8\.4/], ['metformin', /metformin/i], ['walking', /walk/i]] },
  { patient: 'aisha', reason: 'Chest discomfort', facts: [['chest tightness', /chest tightness/i], ['settles with rest', /rest/i], ['latest blood pressure', /144\/88/], ['hypertension', /hypertension/i]] },
  { patient: 'tomas', reason: 'Lab results', facts: [['latest LDL', /3\.8/], ['first LDL', /4\.6/], ['family history', /father|family/i], ['smoking', /smok/i]] },
  { patient: 'grace', reason: 'Medication review', facts: [['lisinopril', /lisinopril/i], ['hydrochlorothiazide', /hydrochlorothiazide/i], ['ibuprofen allergy', /ibuprofen/i]], conflict: ['lisinopril 10 mg or 20 mg', /(?=.*\b10 mg)(?=.*\b20 mg).*/is] },
  { patient: 'daniel', reason: 'Breathing review', facts: [['short of breath', /breath/i], ['missed doses', /miss/i], ['weight loss', /72/], ['smoking', /smok/i]] },
  { patient: 'hana', reason: 'Asthma review', facts: [['night cough', /cough/i], ['budesonide stopped', /budesonide/i], ['salbutamol', /salbutamol/i]] },
  { patient: 'peter', reason: 'New patient visit', facts: [['only blood pressure', /148\/86/]] },
];

/** Held out: written after the prompt was final and not used to change it. Two contradictions, and one agreement that must not be reported as a contradiction. */
export const heldOutPeople: Person[] = [
  { id: 'h1', name: 'Ines Costa', sex: 'female', birth: '1970-04-04', phone: '555 0201', conditions: [['Hypothyroidism', 900]], allergies: [['Latex', 'Skin rash']], meds: [['Levothyroxine', '75 mcg once daily', 220]], bp: [[60, 118, 74]], weight: [[200, 61], [20, 64]],
    notes: [[20, 'Thyroid review', 'Patient has been taking levothyroxine 100 mcg every morning since a hospital stay. Feels tired in the afternoon.']] },
  { id: 'h2', name: 'Omar Aziz', sex: 'male', birth: '1961-10-10', phone: '555 0202', conditions: [['Atrial fibrillation', 500]], allergies: 'none', meds: [['Apixaban', '5 mg twice daily', 300]], bp: [[90, 134, 80], [15, 131, 79]], egfr: [[15, 66]],
    messages: [[2, 'I only take apixaban in the evening now because I forget the morning tablet.']] },
  { id: 'h3', name: 'Julia Brandt', sex: 'female', birth: '1988-08-18', phone: '555 0203', conditions: [['Migraine', 700]], allergies: [['Codeine', 'Vomiting']], meds: [['Propranolol', '40 mg twice daily', 150]], bp: [[150, 124, 78], [12, 116, 72]],
    notes: [[12, 'Migraine review', 'Takes propranolol 40 mg twice daily as recorded. Headaches fell from 8 to 3 days a month.']] },
];
export const heldOut: Gold[] = [
  { patient: 'h1', reason: 'Thyroid review', facts: [['tired', /tired|fatigue/i], ['weight change', /64/]], conflict: ['levothyroxine 75 or 100 mcg', /(?=.*\b75\b)(?=.*\b100\b).*/is] },
  { patient: 'h2', reason: 'Medication review', facts: [['atrial fibrillation', /fibrillation/i], ['missed morning dose', /evening|morning/i]], conflict: ['apixaban twice daily or evening only', /(?=.*twice)(?=.*(evening|once|only)).*/is] },
  { patient: 'h3', reason: 'Migraine review', facts: [['headache days', /\b3\b/], ['propranolol', /propranolol/i], ['blood pressure', /116\/72/]] },
];
