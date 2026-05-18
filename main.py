#!/usr/bin/env python3
"""CLI entry point for CV TUI and PDF export."""

import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cv_app.app import CVApp
from cv_app.pdf_exporter import export_pdf
from cv_app.web_editor import run_editor
from cv_app.web_viewer import run_viewer


def main():
    parser = argparse.ArgumentParser(description="CV TUI viewer, PDF exporter, Web viewer and editor")
    parser.add_argument("--pdf", type=str, metavar="PATH", help="Export resume to PDF file")
    parser.add_argument("--full-detail", action="store_true", help="Include full detail content in PDF export")
    parser.add_argument("--web", action="store_true", help="Launch read-only web viewer")
    parser.add_argument("--edit", action="store_true", help="Launch web editor to edit resume data")
    parser.add_argument("--tui-web", action="store_true", help="Serve TUI app in browser via textual serve")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Web server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Web server port (viewer/tui-web default: 8080, editor default: 5000)")
    args = parser.parse_args()

    if args.pdf:
        export_pdf(args.pdf, full_detail=args.full_detail)
        print(f"PDF exported successfully to: {args.pdf}")
    elif args.edit:
        port = args.port if args.port is not None else 5000
        print(f"Starting web editor at http://{args.host}:{port}")
        try:
            run_editor(host=args.host, port=port)
        except OSError:
            print(f"Error: Port {port} is already in use. Please specify a different port with --port")
            sys.exit(1)
    elif args.web:
        port = args.port if args.port is not None else 8080
        print(f"Starting web viewer at http://{args.host}:{port}")
        try:
            run_viewer(host=args.host, port=port)
        except OSError:
            print(f"Error: Port {port} is already in use. Please specify a different port with --port")
            sys.exit(1)
    elif args.tui_web:
        port = args.port if args.port is not None else 8080
        script_path = os.path.abspath(__file__)
        from textual_serve.server import Server
        server = Server(
            command=f"{sys.executable} {script_path}",
            host=args.host,
            port=port,
        )
        print(f"Serving TUI on http://{args.host}:{port}")
        try:
            server.serve()
        except OSError:
            print(f"Error: Port {port} is already in use. Please specify a different port with --port")
            sys.exit(1)
        except KeyboardInterrupt:
            pass
    else:
        app = CVApp()
        app.run()


if __name__ == "__main__":
    main()
