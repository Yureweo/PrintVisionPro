"""Insert a small, clearly labelled demo dataset (idempotent by serial number)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import Cartridge, Printer  # noqa: E402

PRINTERS = [
    {"name": "DEMO - Office Laser 01", "manufacturer": "HP", "model": "LaserJet Demo",
     "serial_number": "DEMO-PRINTER-001", "location": "Demo office", "status": "unknown"},
    {"name": "DEMO - Office Laser 02", "manufacturer": "Brother", "model": "HL Demo",
     "serial_number": "DEMO-PRINTER-002", "location": "Demo office", "status": "unknown"},
]
CARTRIDGES = [
    {"serial_number": "DEMO-CART-001", "manufacturer": "HP", "model": "Demo Black",
     "color": "black", "status": "available", "location": "Demo warehouse",
     "notes": "DEMO DATA - not real stock"},
    {"serial_number": "DEMO-CART-002", "manufacturer": "HP", "model": "Demo Cyan",
     "color": "cyan", "status": "available", "location": "Demo warehouse",
     "notes": "DEMO DATA - not real stock"},
]


def main():
    app = create_app()
    with app.app_context():
        for item in PRINTERS:
            if not Printer.query.filter_by(serial_number=item["serial_number"]).first():
                db.session.add(Printer(**item))
        for item in CARTRIDGES:
            if not Cartridge.query.filter_by(serial_number=item["serial_number"]).first():
                db.session.add(Cartridge(**item))
        db.session.commit()
        print("Demo records inserted where missing. Remove demo records manually before live use.")


if __name__ == "__main__":
    main()
