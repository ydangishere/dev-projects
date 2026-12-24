import React, { ReactNode, useEffect, useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import { toast } from 'react-toastify'
import { AppBar, Badge, Button, Drawer, IconButton, Menu, MenuItem, Toolbar } from '@mui/material'
import {
  AccountBalance as BankDetailsIcon,
  Assessment as ReportsIcon,
  Badge as StaffIcon,
  CalendarMonth as SchedulerIcon,
  CorporateFare as SuppliersIcon,
  Dashboard as DashboardIcon,
  DirectionsCar as CarsIcon,
  Flag as CountriesIcon,
  Language as LanguageIcon,
  LocationOn as LocationsIcon,
  Mail as MailIcon,
  Menu as MenuIcon,
  MonetizationOn as PricingIcon,
  Notifications as NotificationsIcon,
  People as UsersIcon,
  ReceiptLong as BookingsIcon,
  Settings as SettingsIcon,
} from '@mui/icons-material'
import { BrandLogo } from ':design-system'
import env from '@/config/env.config'
import DemoBar from '@/components/DemoBar'
import { NotificationContextType, useNotificationContext } from '@/context/NotificationContext'
import { useUserContext, UserContextType } from '@/context/UserContext'
import { strings as commonStrings } from '@/lang/common'
import { strings as dashboardStrings } from '@/lang/dashboard'
import { strings } from '@/lang/header'
import * as BankDetailsService from '@/services/BankDetailsService'
import * as UserService from '@/services/UserService'
import * as helper from '@/utils/helper'
import * as langHelper from '@/utils/langHelper'
import Avatar from './Avatar'

import '@/assets/css/header.css'

interface NavItem {
  to: string
  label: string
  icon: ReactNode
  /** Shown when the module is not a working feature */
  tag?: string
}

const isDemo = import.meta.env.VITE_DEMO === 'true'

const Header = () => {
  const navigate = useNavigate()
  const { user } = useUserContext() as UserContextType
  const { notificationCount } = useNotificationContext() as NotificationContextType
  const [menu, setMenu] = useState<{ name: 'language' | 'account', anchor: HTMLElement } | null>(null)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [showBankDetails, setShowBankDetails] = useState(false)

  const userId = user?._id
  const language = helper.getLanguage(langHelper.getLanguage())

  useEffect(() => {
    const init = async () => {
      if (userId) {
        try {
          const bankDetails = await BankDetailsService.getBankDetails()
          setShowBankDetails(!!bankDetails?.showBankDetailsPage)
        } catch (err) {
          helper.error(err)
        }
      }
    }

    init()
  }, [userId])

  const groups: { title: string, items: NavItem[] }[] = [
    {
      title: dashboardStrings.GROUP_OPERATIONS,
      items: [
        { to: '/', label: dashboardStrings.OVERVIEW, icon: <DashboardIcon /> },
        { to: '/bookings', label: dashboardStrings.BOOKINGS, icon: <BookingsIcon /> },
        { to: '/scheduler', label: strings.SCHEDULER, icon: <SchedulerIcon /> },
      ],
    },
    {
      title: dashboardStrings.GROUP_RESOURCES,
      items: [
        { to: '/cars', label: strings.CARS, icon: <CarsIcon /> },
        { to: '/locations', label: strings.LOCATIONS, icon: <LocationsIcon /> },
        { to: '/countries', label: strings.COUNTRIES, icon: <CountriesIcon /> },
        { to: '/suppliers', label: strings.COMPANIES, icon: <SuppliersIcon /> },
      ],
    },
    {
      title: dashboardStrings.GROUP_MANAGEMENT,
      items: [
        { to: '/users', label: strings.USERS, icon: <UsersIcon /> },
        { to: '/reports', label: dashboardStrings.REPORTS, icon: <ReportsIcon /> },
        { to: '/staff', label: dashboardStrings.STAFF, icon: <StaffIcon />, tag: dashboardStrings.PROTOTYPE },
        { to: '/pricing', label: strings.PRICING, icon: <PricingIcon />, tag: dashboardStrings.REFERENCE },
        ...(showBankDetails ? [{ to: '/bank-details', label: strings.BANK_DETAILS, icon: <BankDetailsIcon /> }] : []),
        { to: '/settings', label: strings.SETTINGS, icon: <SettingsIcon /> },
      ],
    },
    {
      title: dashboardStrings.GROUP_HELP,
      items: [{ to: '/contact', label: strings.CONTACT, icon: <MailIcon /> }],
    },
  ]

  const changeLanguage = async (code: string) => {
    setMenu(null)
    if (code === UserService.getLanguage()) {
      return
    }
    if (user) {
      const status = await UserService.updateLanguage({ id: user._id as string, language: code })
      if (status !== 200) {
        toast(commonStrings.CHANGE_LANGUAGE_ERROR, { type: 'error' })
        return
      }
    }
    UserService.setLanguage(code)
    navigate(0)
  }

  const navigation = (
    <nav aria-label={dashboardStrings.MENU} className="bk-nav">
      {groups.map(({ title, items }) => (
        <div key={title}>
          <h2>{title}</h2>
          <ul>
            {items.map(({ to, label, icon, tag }) => (
              <li key={to}>
                <NavLink to={to} end={to === '/'} onClick={() => setDrawerOpen(false)}>
                  {icon}
                  <span>{label}</span>
                  {tag && <span className="bk-nav__tag">{tag}</span>}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  )

  return (
    <div className="header">
      <a href="#main" className="bk-skip">{dashboardStrings.SKIP_TO_CONTENT}</a>
      <AppBar position="fixed" color="inherit" elevation={0} className="bk-header">
        <Toolbar className="toolbar">
          {user && (
            <IconButton edge="start" aria-label={dashboardStrings.MENU} onClick={() => setDrawerOpen(true)} className="bk-header__burger">
              <MenuIcon />
            </IconButton>
          )}
          <Link to="/" className="bk-logo"><BrandLogo name={env.WEBSITE_NAME} /></Link>
          {isDemo && user && <DemoBar compact />}
          <div className="bk-header__actions">
            <Button color="inherit" startIcon={<LanguageIcon />} aria-haspopup="menu" onClick={(e) => setMenu({ name: 'language', anchor: e.currentTarget })}>
              {language?.label}
            </Button>
            {user && (
              <>
                <IconButton component={Link} to="/notifications" aria-label={`${dashboardStrings.NOTIFICATIONS} (${notificationCount})`}>
                  <Badge badgeContent={notificationCount} color="error"><NotificationsIcon /></Badge>
                </IconButton>
                <IconButton aria-label={dashboardStrings.ACCOUNT} aria-haspopup="menu" onClick={(e) => setMenu({ name: 'account', anchor: e.currentTarget })}>
                  <Avatar record={user} type={user.type} size="small" readonly />
                </IconButton>
              </>
            )}
          </div>
        </Toolbar>
      </AppBar>
      {isDemo && !user && <DemoBar />}

      {user && (
        <>
          <aside className="bk-sidebar">{navigation}</aside>
          <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)}>{navigation}</Drawer>
        </>
      )}

      <Menu open={menu?.name === 'language'} anchorEl={menu?.anchor} onClose={() => setMenu(null)}>
        {env._LANGUAGES.map(({ code, label }) => (
          <MenuItem key={code} selected={code === language?.code} onClick={() => changeLanguage(code)}>{label}</MenuItem>
        ))}
      </Menu>
      <Menu open={menu?.name === 'account'} anchorEl={menu?.anchor} onClose={() => setMenu(null)}>
        <MenuItem
          onClick={() => {
            setMenu(null)
            navigate('/settings')
          }}
        >
          {strings.SETTINGS}
        </MenuItem>
        <MenuItem
          onClick={async () => {
            setMenu(null)
            await UserService.signout()
          }}
        >
          {strings.SIGN_OUT}
        </MenuItem>
      </Menu>
    </div>
  )
}

export default Header
