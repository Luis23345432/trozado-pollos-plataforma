import { NavLink, Outlet, useNavigate } from 'react-router'
import { LogIn, LogOut, Monitor, Moon, Sun, UserRound } from 'lucide-react'
import { useApp } from '@/lib/contexto'
import { horaSeg } from '@/lib/formato'
import { useReloj } from '@/hooks/useReloj'
import { cn } from '@/lib/utils'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import type { Tema } from '@/lib/tema'

const ROLES = { operador: 'Operador', supervisor: 'Supervisor', admin: 'Administrador' }

function Enlace({ to, children }: { to: string; children: string }) {
  return (
    <NavLink
      to={to}
      end={to === '/'}
      className={({ isActive }) =>
        cn(
          'relative flex h-12 shrink-0 items-center px-3 md:h-14 text-[0.95rem] font-medium text-tinta-2 transition-colors hover:text-tinta',
          isActive && 'text-tinta after:absolute after:inset-x-3 after:bottom-0 after:h-[3px] after:rounded-t after:bg-tinta',
        )
      }
    >
      {children}
    </NavLink>
  )
}

function Reloj() {
  const ahora = useReloj()
  return (
    <span className="cifras hidden text-[0.95rem] font-medium text-tinta-2 sm:inline" title="Hora de la planta">
      {horaSeg(ahora)}
    </span>
  )
}

export function Marco() {
  const { lineas, lineaId, setLineaId, usuario, esAdmin, salir, tema, setTema } = useApp()
  const navegar = useNavigate()
  const IconoTema = tema === 'claro' ? Sun : tema === 'oscuro' ? Moon : Monitor

  return (
    <div className="flex min-h-svh flex-col">
      <header className="sticky top-0 z-30 border-b border-filete bg-superficie/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1920px] flex-wrap items-center gap-x-4 px-4 md:h-14 md:flex-nowrap lg:px-6">
          <span className="ancho-max flex h-14 items-center text-[1.05rem] font-bold tracking-tight whitespace-nowrap">Conteo de trozado</span>

          <Select value={String(lineaId)} onValueChange={(v) => setLineaId(Number(v))}>
            <SelectTrigger aria-label="Línea" className="h-8 min-w-28 border-filete bg-transparent font-medium">
              <SelectValue>{lineas.find((l) => l.id === lineaId)?.nombre ?? 'Línea'}</SelectValue>
            </SelectTrigger>
            <SelectContent>
              {lineas.map((l) => (
                <SelectItem key={l.id} value={String(l.id)}>
                  {l.nombre}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          <nav className="order-last -mx-1 flex w-full items-center overflow-x-auto md:order-none md:mx-0 md:ml-2 md:w-auto" aria-label="Secciones">
            <Enlace to="/">En vivo</Enlace>
            <Enlace to="/historico">Histórico</Enlace>
            {esAdmin && <Enlace to="/configuracion">Configuración</Enlace>}
          </nav>

          <div className="ml-auto flex items-center gap-3">
            <Reloj />
            <DropdownMenu>
              <DropdownMenuTrigger
                aria-label="Tema"
                className="grid size-8 place-items-center rounded-md text-tinta-2 hover:bg-superficie-2 hover:text-tinta"
              >
                <IconoTema className="size-4" />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-40">
                <DropdownMenuRadioGroup value={tema} onValueChange={(v) => setTema(v as Tema)}>
                  <DropdownMenuRadioItem value="claro">Claro</DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="oscuro">Oscuro</DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="sistema">Como el sistema</DropdownMenuRadioItem>
                </DropdownMenuRadioGroup>
              </DropdownMenuContent>
            </DropdownMenu>
            {usuario ? (
              <DropdownMenu>
                <DropdownMenuTrigger className="flex h-8 items-center gap-2 rounded-md px-2 text-sm font-medium hover:bg-superficie-2">
                  <UserRound className="size-4 text-tinta-2" />
                  {usuario.nombre}
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-52">
                  {/* En Base UI la etiqueta debe ir dentro de un grupo, o el menú falla al abrirse. */}
                  <DropdownMenuGroup>
                    <DropdownMenuLabel className="font-normal text-tinta-2">
                      {usuario.usuario}, {ROLES[usuario.rol].toLowerCase()}
                    </DropdownMenuLabel>
                  </DropdownMenuGroup>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem
                    onClick={async () => {
                      await salir()
                      navegar('/')
                    }}
                  >
                    <LogOut className="size-4" /> Cerrar sesión
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : (
              <NavLink
                to="/ingresar"
                className="flex h-8 items-center gap-2 rounded-md px-2 text-sm font-medium text-tinta-2 hover:bg-superficie-2 hover:text-tinta"
              >
                <LogIn className="size-4" /> Ingresar
              </NavLink>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-[1920px] flex-1 px-4 py-5 lg:px-6">
        <Outlet />
      </main>
    </div>
  )
}
