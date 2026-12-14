import csv
from pathlib import Path


def export(rows, folder, pdf=False):
    directory = Path(folder)
    directory.mkdir(mode=0o700)
    columns = [k for k in rows[0] if k != "evidence"] + ["sources"]
    with (directory / "queue.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, columns, extrasaction="ignore", quoting=csv.QUOTE_ALL)
        writer.writeheader()
        for row in rows:
            writer.writerow(dict(row, sources=" ".join(m["source"] for m in row["evidence"])))
    counts = [f"{len(rows)} tickets", f"{sum(r['escalate'] for r in rows)} escalations",
              f"{sum(r['sla'] == 'overdue' for r in rows)} overdue"]
    lines = ["SupportPilot AI | Queue review", "    ".join(counts), ""]
    for r in sorted(rows, key=lambda item: not item["escalate"]):
        lines += [f"{r['id']}    {r['team']}    {r['priority']}    {r['sla']}    {r['review']}",
                  r["summary"], r["action"], ""]
    (directory / "review.md").write_text("\n\n".join(lines), encoding="utf-8")
    if pdf:
        from reportlab.pdfgen.canvas import Canvas
        canvas = Canvas(str(directory / "review.pdf"), pagesize=(612, 792), invariant=1)
        y = 740
        for i, line in enumerate(lines):
            if y < 120 and i % 4 == 3:
                canvas.showPage()
                y = 740
            canvas.setFillColorRGB(0.06, 0.24, 0.29)
            canvas.setFont("Helvetica-Bold" if i % 4 == 3 or not i else "Helvetica", 10)
            canvas.drawString(38, y, line)
            y -= 16
        canvas.save()
