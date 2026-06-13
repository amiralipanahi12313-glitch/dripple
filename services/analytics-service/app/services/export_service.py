"""Export Service - Data export in multiple formats"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
import json
import csv
import io
import logging

logger = logging.getLogger(__name__)


class ExportService:
    """Exports analytics data in JSON, CSV, and Excel formats."""

    async def export_json(self, data: Any) -> str:
        """Export data as JSON string."""
        return json.dumps(data, indent=2, default=str, ensure_ascii=False)

    async def export_csv(self, data: List[Dict[str, Any]], filename: str = "export") -> str:
        """Export data as CSV string."""
        if not data:
            return ""

        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)

        return output.getvalue()

    async def export_excel(self, data: List[Dict[str, Any]], filename: str = "export") -> bytes:
        """Export data as Excel file."""
        try:
            import pandas as pd
            df = pd.DataFrame(data)
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='Data', index=False)
            return output.getvalue()
        except ImportError:
            logger.warning("pandas/openpyxl not installed, falling back to CSV")
            csv_data = await self.export_csv(data, filename)
            return csv_data.encode('utf-8')

    async def export_pdf(self, data: Dict[str, Any]) -> bytes:
        """Generate a simple PDF report."""
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.pdfgen import canvas

            buffer = io.BytesIO()
            c = canvas.Canvas(buffer, pagesize=A4)
            c.setFont("Helvetica", 16)
            c.drawString(50, 800, "Dripple Analytics Report")
            c.setFont("Helvetica", 10)
            c.drawString(50, 770, f"Generated: {datetime.now(timezone.utc).isoformat()}")

            y = 740
            for key, value in data.items():
                if isinstance(value, dict):
                    c.setFont("Helvetica-Bold", 12)
                    c.drawString(50, y, str(key))
                    y -= 20
                    c.setFont("Helvetica", 10)
                    for k, v in value.items():
                        c.drawString(70, y, f"{k}: {v}")
                        y -= 15
                else:
                    c.drawString(50, y, f"{key}: {value}")
                    y -= 15

                if y < 50:
                    c.showPage()
                    y = 800

            c.save()
            return buffer.getvalue()
        except ImportError:
            logger.warning("reportlab not installed")
            return b"PDF generation not available"
