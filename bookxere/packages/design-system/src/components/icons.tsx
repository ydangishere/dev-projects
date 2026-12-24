import type { ReactNode } from 'react'

const Icon = ({ children }: { children: ReactNode }) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
)

export const CheckIcon = () => <Icon><circle cx="12" cy="12" r="9" /><path d="m8.5 12 2.5 2.5 4.5-5" /></Icon>
export const ClockIcon = () => <Icon><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></Icon>
export const CrossIcon = () => <Icon><circle cx="12" cy="12" r="9" /><path d="m9 9 6 6m0-6-6 6" /></Icon>
export const InfoIcon = () => <Icon><circle cx="12" cy="12" r="9" /><path d="M12 11v5m0-8v.01" /></Icon>
export const WarningIcon = () => <Icon><path d="M12 4 2.8 20h18.4L12 4Z" /><path d="M12 10v4m0 3v.01" /></Icon>
export const DashIcon = () => <Icon><circle cx="12" cy="12" r="9" /><path d="M8 12h8" /></Icon>
export const SearchIcon = () => <Icon><circle cx="11" cy="11" r="6.5" /><path d="m16 16 4.5 4.5" /></Icon>
