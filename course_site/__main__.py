"""Arranca el sitio del curso: `uv run python -m course_site`."""

from __future__ import annotations

import argparse
import os
import threading
import webbrowser
from pathlib import Path

from .server import make_server

REPO_ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m course_site",
        description="Abre el curso CS-480 en tu navegador, en local.",
    )
    parser.add_argument("--port", type=int, default=8480, help="Puerto local (por defecto 8480)")
    parser.add_argument(
        "--videos", type=Path, default=None, help="Carpeta de videos (por defecto ./videos)"
    )
    parser.add_argument(
        "--no-browser", action="store_true", help="No abrir el navegador automáticamente"
    )
    parser.add_argument(
        "--allow-host",
        action="append",
        default=[],
        metavar="DOMINIO",
        help="Acepta visitas por un túnel con este dominio (ej. trycloudflare.com). "
        "Exige --password o la variable CS480_PASSWORD.",
    )
    parser.add_argument(
        "--password",
        default=os.environ.get("CS480_PASSWORD"),
        help="Contraseña que pide el navegador (usuario: cualquiera)",
    )
    args = parser.parse_args(argv)

    if args.allow_host and not args.password:
        parser.error("--allow-host necesita --password o la variable CS480_PASSWORD")
    server = make_server(
        REPO_ROOT,
        port=args.port,
        videos_dir=args.videos,
        allowed_hosts=tuple(args.allow_host),
        password=args.password,
    )
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    totals = server.RequestHandlerClass.state.catalog["totals"]  # type: ignore[attr-defined]
    print(f"CS-480 listo en {url}")
    print(
        f"  {totals['modules']} módulos · {totals['lectures']} clases · "
        f"{totals['exercises']} ejercicios · {totals['exams']} pruebas"
    )
    print("  Ctrl+C para cerrar.")
    if not args.no_browser:
        threading.Timer(0.6, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nHasta la próxima clase.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
