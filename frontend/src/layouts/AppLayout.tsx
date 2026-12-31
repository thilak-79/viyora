import { useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { ChevronLeft, ChevronRight, Menu, X } from 'lucide-react'
import { SidebarNav } from '@/components/SidebarNav'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Separator } from '@/components/ui/separator'
import { NAV_ITEMS } from '@/config/navigation'
import { useAuth } from '@/context/AuthContext'
import { cn } from '@/lib/utils'

export function AppLayout() {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()
  const { authMode, user, signOut } = useAuth()
  const [logoutFailed, setLogoutFailed] = useState(false)

  const activeItem =
    NAV_ITEMS.find((item) =>
      item.path === '/' ? location.pathname === '/' : location.pathname.startsWith(item.path),
    ) ?? NAV_ITEMS[0]

  return (
    <div className="min-h-screen bg-background text-foreground flex">
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          'hidden lg:flex flex-col border-r border-border bg-sidebar transition-all duration-200 shrink-0',
          collapsed ? 'w-[72px]' : 'w-64',
        )}
      >
        <div
          className={cn(
            'h-16 flex items-center border-b border-sidebar-border px-4 text-sidebar-foreground',
            collapsed ? 'justify-center' : 'justify-between',
          )}
        >
          {!collapsed && (
            <div className="flex items-center gap-2.5">
              <div className="h-7 w-7 rounded-md bg-sidebar-primary flex items-center justify-center text-sidebar-primary-foreground font-semibold text-sm">
                V
              </div>
              <span className="font-semibold tracking-tight text-sidebar-foreground">Viyora</span>
            </div>
          )}
          <Button
            variant="ghost"
            size="icon"
            className="text-sidebar-foreground/80 hover:bg-sidebar-accent hover:text-sidebar-foreground"
            onClick={() => setCollapsed((prev) => !prev)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </Button>
        </div>

        <div className="flex-1 overflow-y-auto">
          <SidebarNav collapsed={collapsed} />
        </div>
      </aside>

      {/* Mobile Navigation Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="fixed inset-0 bg-foreground/20 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="fixed inset-y-0 left-0 w-72 bg-sidebar border-r border-border flex flex-col shadow-lg">
            <div className="h-16 flex items-center justify-between border-b border-border px-4">
              <div className="flex items-center gap-2">
                <div className="h-7 w-7 rounded-md bg-primary flex items-center justify-center text-primary-foreground font-semibold text-sm">
                  V
                </div>
                <span className="font-semibold tracking-tight text-foreground">Viyora</span>
              </div>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => setMobileOpen(false)}
                aria-label="Close navigation"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
            <div className="flex-1 overflow-y-auto">
              <SidebarNav onNavigate={() => setMobileOpen(false)} />
            </div>
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 border-b border-border bg-card px-4 sm:px-6 flex items-center justify-between gap-4 sticky top-0 z-30">
          <div className="flex items-center gap-3 min-w-0">
            <Button
              variant="ghost"
              size="icon"
              className="lg:hidden shrink-0"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </Button>
            <Separator orientation="vertical" className="h-5 lg:hidden" />
            <h1 className="text-base font-semibold tracking-tight text-foreground truncate">
              {activeItem.title}
            </h1>
          </div>

          {authMode === 'supabase' ? (
            <div className="flex min-w-0 items-center gap-2">
              <span className="hidden truncate text-xs text-muted-foreground sm:block">
                {user?.email}
              </span>
              <Button type="button" variant="outline" size="sm" onClick={async () => {
                setLogoutFailed(false)
                try {
                  await signOut()
                } catch {
                  setLogoutFailed(true)
                }
              }}>Sign out</Button>
            </div>
          ) : (
            <Badge variant="outline" className="shrink-0 text-xs font-medium">
              Fintech Workspace
            </Badge>
          )}
        </header>
        {logoutFailed && <p role="alert" className="p-3 text-sm text-destructive">Sign out failed. Try again.</p>}

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
