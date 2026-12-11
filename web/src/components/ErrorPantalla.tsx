import { Component, type ReactNode } from "react";

/** Si una pantalla falla, muestra un aviso en lugar de dejar la página en blanco. */
export class ErrorPantalla extends Component<
  { children: ReactNode },
  { error: Error | null }
> {
  state = { error: null as Error | null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error) {
    console.error("Error en la pantalla:", error);
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="flex min-h-svh items-center justify-center bg-plano p-6">
        <div className="panel max-w-md p-6">
          <h1 className="ancho text-lg font-bold">
            Algo falló en esta pantalla
          </h1>
          <p className="mt-2 text-sm text-tinta-2">
            El conteo sigue funcionando: este error es solo de la página.
            Recárgala para continuar.
          </p>
          <pre className="mt-4 max-h-32 overflow-auto rounded-md bg-superficie-2 p-3 text-xs text-tinta-2">
            {this.state.error.message}
          </pre>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="mt-4 h-9 rounded-md bg-tinta px-4 text-sm font-medium text-superficie"
          >
            Recargar
          </button>
        </div>
      </div>
    );
  }
}
