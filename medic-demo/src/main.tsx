import '@fontsource/be-vietnam-pro/400.css';
import '@fontsource/be-vietnam-pro/500.css';
import '@fontsource/be-vietnam-pro/600.css';
import '@fontsource/be-vietnam-pro/700.css';
import '@fontsource/be-vietnam-pro/800.css';
import '@fontsource-variable/inter/index.css';
import '@mantine/core/styles.css';
import '@mantine/notifications/styles.css';
import './design/global.css';
import './pages/pages.css';
import { Button, MantineProvider } from '@mantine/core';
import { Notifications } from '@mantine/notifications';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { createBrowserRouter, createHashRouter, Outlet, RouterProvider, useRouteError } from 'react-router';
import { AppFrame } from './components/AppFrame';
import { StateMessage } from './components/ui';
import { StoreProvider, useStore } from './data/store';
import { cssVariablesResolver, theme } from './design/theme';
import { HOSTED } from './hosted';
import { AppointmentsPage } from './pages/Appointments';
import { ConsultationPage } from './pages/Consultation';
import { DashboardPage } from './pages/Dashboard';
import { PatientPage, PatientsPage } from './pages/Patients';
import { PlanPage } from './pages/Plan';
import { Missing } from './pages/shared';

const appNav = [{ to: '/', label: 'Dashboard' }, { to: '/appointments', label: 'Appointments' }, { to: '/patients', label: 'Patients' }];
const designNav = [
  { to: '/brand', label: 'Brand' }, { to: '/foundations', label: 'Foundations' }, { to: '/components', label: 'Components' },
  { to: '/ai-review', label: 'AI review' }, { to: '/states', label: 'States' },
];

function Session() {
  const { reset } = useStore();
  return <><span className="pg-synthetic">{HOSTED ? 'Online demo, synthetic data' : 'Synthetic data'}</span><Button size="xs" variant="subtle" color="white" onClick={() => void reset()}>Reset demo</Button></>;
}
function Crash() {
  console.error(useRouteError());
  return <AppFrame nav={appNav}><StateMessage tone="critical" title="This page stopped working" action="Reload" onAction={() => location.assign(import.meta.env.BASE_URL)}>Saved records are not affected.</StateMessage></AppFrame>;
}
const showcase = (name: 'BrandPage' | 'FoundationsPage' | 'ComponentsPage' | 'AiPage' | 'StatesPage') => async () => ({ Component: (await import('./showcase/pages'))[name] });

// A static host cannot answer /patients/linh after a reload, so the online demo keeps the route after #.
const router = (HOSTED ? createHashRouter : createBrowserRouter)([
  { element: <StoreProvider><AppFrame nav={appNav} aside={<Session />}><Outlet /></AppFrame></StoreProvider>, errorElement: <Crash />, children: [
    { path: '/', element: <DashboardPage /> }, { path: '/appointments', element: <AppointmentsPage /> }, { path: '/patients', element: <PatientsPage /> }, { path: '/patients/:id', element: <PatientPage /> },
    { path: '/visits/:id', element: <ConsultationPage /> }, { path: '/visits/:id/plan', element: <PlanPage /> }, { path: '*', element: <Missing what="Page" /> },
  ] },
  { element: <AppFrame nav={designNav}><Outlet /></AppFrame>, errorElement: <Crash />, hydrateFallbackElement: <span />, children: [
    { path: '/brand', lazy: showcase('BrandPage') }, { path: '/foundations', lazy: showcase('FoundationsPage') }, { path: '/components', lazy: showcase('ComponentsPage') }, { path: '/ai-review', lazy: showcase('AiPage') }, { path: '/states', lazy: showcase('StatesPage') },
  ] },
]);

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <MantineProvider theme={theme} cssVariablesResolver={cssVariablesResolver} forceColorScheme="light">
      <Notifications position="bottom-right" limit={2} autoClose={2500} />
      <RouterProvider router={router} />
    </MantineProvider>
  </StrictMode>
);
