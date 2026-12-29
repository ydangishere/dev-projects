import type { ReactNode } from 'react';
import { NavLink } from 'react-router';

export function AppFrame({ nav, aside, children }: { nav: { to: string; label: string }[]; aside?: ReactNode; children: ReactNode }) {
  return (
    <div className="cc-frame">
      <a className="cc-skip" href="#main" onClick={(e) => { e.preventDefault(); document.getElementById('main')?.focus(); }}>Skip to content</a>
      <header className="cc-top">
        <span className="cc-brand"><img src={`${import.meta.env.BASE_URL}mark.svg`} alt="" width={28} height={28} />Care Concept</span>
        <nav aria-label="Main">{nav.map((n) => <NavLink key={n.to} to={n.to} end={n.to === '/'}>{n.label}</NavLink>)}</nav>
        {aside && <aside aria-label="Session">{aside}</aside>}
      </header>
      <main id="main" tabIndex={-1}>{children}</main>
    </div>
  );
}
