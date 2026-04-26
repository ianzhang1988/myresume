#!/usr/bin/env python3
"""CLI entry point for CV TUI and PDF export."""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cv_app.app import CVApp
from cv_app.pdf_exporter import export_pdf
from cv_app.web_editor import run_editor


def main():
    parser = argparse.ArgumentParser(description="CV TUI viewer, PDF exporter and Web editor")
    parser.add_argument("--pdf", type=str, metavar="PATH", help="Export resume to PDF file")
    parser.add_argument("--full-detail", action="store_true", help="Include full detail content in PDF export")
    parser.add_argument("--edit", action="store_true", help="Launch web editor to edit resume data")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Web editor host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="Web editor port (default: 5000)")
    args = parser.parse_args()

    if args.pdf:
        export_pdf(args.pdf, full_detail=args.full_detail)
        print(f"PDF exported successfully to: {args.pdf}")
    elif args.edit:
        print(f"Starting web editor at http://{args.host}:{args.port}")
        run_editor(host=args.host, port=args.port)
    else:
        app = CVApp()
        app.run()


if __name__ == "__main__":
    main()
