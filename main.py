#!/usr/bin/env python3
"""CLI entry point for CV TUI and PDF export."""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cv_app.app import CVApp
from cv_app.pdf_exporter import export_pdf


def main():
    parser = argparse.ArgumentParser(description="CV TUI viewer and PDF exporter")
    parser.add_argument("--pdf", type=str, metavar="PATH", help="Export resume to PDF file")
    parser.add_argument("--full-detail", action="store_true", help="Include full detail content in PDF export")
    args = parser.parse_args()

    if args.pdf:
        export_pdf(args.pdf, full_detail=args.full_detail)
        print(f"PDF exported successfully to: {args.pdf}")
    else:
        app = CVApp()
        app.run()


if __name__ == "__main__":
    main()
