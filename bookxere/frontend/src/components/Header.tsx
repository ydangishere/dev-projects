import React, { memo, useState } from 'react'
import { Link, NavLink, useNavigate } from 'react-router-dom'
import {
  AppBar,
  Badge,
  Button,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemText,
  Menu,
  MenuItem,
  Toolbar,
} from '@mui/material'
import { Menu as MenuIcon, Notifications as NotificationsIcon } from '@mui/icons-material'
import { toast } from 'react-toastify'
import { CircleFlag } from 'react-circle-flags'
import { BrandLogo } from ':design-system'
import env from '@/config/env.config'
import { NotificationContextType, useNotificationContext } from '@/context/NotificationContext'
import { useUserContext, UserContextType } from '@/context/UserContext'
import { strings as commonStrings } from '@/lang/common'
import { strings as flowStrings } from '@/lang/flow'
import { strings } from '@/lang/header'
import { strings as suStrings } from '@/lang/sign-up'
import * as PaymentService from '@/services/PaymentService'
import * as UserService from '@/services/UserService'
import * as helper from '@/utils/helper'
import * as langHelper from '@/utils/langHelper'
import Avatar from './Avatar'


type OpenMenu = 'language' | 'currency' | 'account'

const Header = () => {
  const navigate = useNavigate()
  const { user, userLoaded } = useUserContext() as UserContextType
  const { notificationCount } = useNotificationContext() as NotificationContextType
  const [menu, setMenu] = useState<{ name: OpenMenu, anchor: HTMLElement } | null>(null)
  const [drawerOpen, setDrawerOpen] = useState(false)

  const language = helper.getLanguage(langHelper.getLanguage())

  const mainLinks = [
    { to: '/', label: strings.HOME },
    { to: '/locations', label: strings.LOCATIONS },
    ...(env.HIDE_SUPPLIERS ? [] : [{ to: '/suppliers', label: strings.SUPPLIERS }]),
    ...(user ? [{ to: '/bookings', label: strings.BOOKINGS }] : []),
  ]
  const moreLinks = [
    { to: '/faq', label: strings.FAQ },
    { to: '/contact', label: strings.CONTACT },
    { to: '/about', label: strings.ABOUT },
  ]
  const guestLinks = userLoaded && !user
    ? [{ to: '/sign-in', label: strings.SIGN_IN }, { to: '/sign-up', label: suStrings.SIGN_UP }]
    : []

  const openMenu = (name: OpenMenu) => (e: React.MouseEvent<HTMLElement>) => setMenu({ name, anchor: e.currentTarget })
  const menuProps = (name: OpenMenu) => ({
    open: menu?.name === name,
    anchorEl: menu?.anchor,
    onClose: () => setMenu(null),
  })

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

  const changeCurrency = (code: string) => {
    setMenu(null)
    if (code !== PaymentService.getCurrency()) {
      PaymentService.setCurrency(code)
      navigate(0)
    }
  }

  const goTo = (path: string) => () => {
    setMenu(null)
    navigate(path)
  }

  return (
    <>
      <AppBar position="sticky" color="inherit" elevation={0} className="bk-header">
        <Toolbar className="bk-header__bar">
          <IconButton edge="start" aria-label={flowStrings.MENU} onClick={() => setDrawerOpen(true)} className="bk-header__burger">
            <MenuIcon />
          </IconButton>
          <Link to="/" className="bk-logo"><BrandLogo name={env.WEBSITE_NAME} /></Link>

          <nav aria-label={flowStrings.MENU} className="bk-header__nav">
            {mainLinks.map(({ to, label }) => <NavLink key={to} to={to} end={to === '/'}>{label}</NavLink>)}
          </nav>

          <div className="bk-header__actions">
            <Button color="inherit" className="bk-header__currency" onClick={openMenu('currency')} aria-haspopup="menu" aria-label={`${flowStrings.CURRENCY}: ${PaymentService.getCurrency()}`}>
              {PaymentService.getCurrency()}
            </Button>
            <IconButton onClick={openMenu('language')} aria-haspopup="menu" aria-label={`${strings.LANGUAGE}: ${language?.label}`}>
              <CircleFlag countryCode={language?.countryCode as string} width={24} height={24} alt="" />
            </IconButton>
            {user && (
              <>
                <IconButton component={Link} to="/notifications" aria-label={`${strings.NOTIFICATIONS} (${notificationCount})`}>
                  <Badge badgeContent={notificationCount} color="error"><NotificationsIcon /></Badge>
                </IconButton>
                <IconButton onClick={openMenu('account')} aria-haspopup="menu" aria-label={flowStrings.ACCOUNT}>
                  <Avatar loggedUser={user} user={user} size="small" readonly />
                </IconButton>
              </>
            )}
            {guestLinks.length > 0 && (
              <div className="bk-header__guest">
                <Button component={Link} to="/sign-up" variant="outlined">{suStrings.SIGN_UP}</Button>
                <Button component={Link} to="/sign-in" variant="contained">{strings.SIGN_IN}</Button>
              </div>
            )}
          </div>
        </Toolbar>
      </AppBar>

      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)}>
        <nav aria-label={flowStrings.MENU}>
          <List sx={{ width: 280 }}>
            {[...mainLinks, ...guestLinks, ...moreLinks].map(({ to, label }) => (
              <ListItemButton key={to} component={NavLink} to={to} onClick={() => setDrawerOpen(false)}>
                <ListItemText primary={label} />
              </ListItemButton>
            ))}
            <ListItemButton onClick={openMenu('currency')} aria-haspopup="menu">
              <ListItemText primary={`${flowStrings.CURRENCY}: ${PaymentService.getCurrency()}`} />
            </ListItemButton>
          </List>
        </nav>
      </Drawer>

      <Menu {...menuProps('currency')}>
        {env.CURRENCIES.map(({ code }) => (
          <MenuItem key={code} selected={code === PaymentService.getCurrency()} onClick={() => changeCurrency(code)}>{code}</MenuItem>
        ))}
      </Menu>
      <Menu {...menuProps('language')}>
        {env._LANGUAGES.map(({ code, label, countryCode }) => (
          <MenuItem key={code} selected={code === language?.code} onClick={() => changeLanguage(code)}>
            <CircleFlag countryCode={countryCode as string} width={20} height={20} alt="" style={{ marginRight: 12 }} />
            {label}
          </MenuItem>
        ))}
      </Menu>
      <Menu {...menuProps('account')}>
        <MenuItem onClick={goTo('/bookings')}>{strings.BOOKINGS}</MenuItem>
        <MenuItem onClick={goTo('/settings')}>{flowStrings.PROFILE}</MenuItem>
        <MenuItem
          onClick={() => {
            setMenu(null)
            UserService.signout(true, false)
          }}
        >
          {strings.SIGN_OUT}
        </MenuItem>
      </Menu>
    </>
  )
}

export default memo(Header)
