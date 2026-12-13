"""PDF export generator for controlled SOP versions using PyMuPDF."""

from __future__ import annotations

import html
import io
from datetime import datetime, timezone

import pymupdf

from app.schemas.sop import SOPVersionDetail


def render_sop_version_pdf(detail: SOPVersionDetail) -> bytes:
    """Render a controlled SOPVersionDetail to multi-page A4 PDF bytes with page numbers."""
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    html_doc = _build_sop_html(detail, generated_at)

    story = pymupdf.Story(html=html_doc)
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (48, 64, -48, -56)

    buffer = io.BytesIO()
    doc_writer = pymupdf.DocumentWriter(buffer)
    more = True
    while more:
        dev = doc_writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev, pymupdf.Matrix(1, 1))
        doc_writer.end_page()
    doc_writer.close()

    writer = pymupdf.open(stream=buffer.getvalue(), filetype="pdf")

    # Stamp consistent running headers and "Page X of Y" footers on every page.
    total_pages = len(writer)
    header_text = (
        f"{detail.sop_code} | {detail.title} | v{detail.version_number} "
        f"[{detail.status.value.upper()}]"
    )
    for page_index in range(total_pages):
        page = writer[page_index]
        page.insert_text(
            pymupdf.Point(48, 36),
            header_text[:105],
            fontsize=8.5,
            color=(0.35, 0.4, 0.45),
        )
        page.draw_line(
            pymupdf.Point(48, 44),
            pymupdf.Point(mediabox.width - 48, 44),
            color=(0.82, 0.85, 0.88),
            width=0.5,
        )
        footer_left = f"Controlled Document Export | Generated {generated_at}"
        footer_right = f"Page {page_index + 1} of {total_pages}"
        page.draw_line(
            pymupdf.Point(48, mediabox.height - 42),
            pymupdf.Point(mediabox.width - 48, mediabox.height - 42),
            color=(0.82, 0.85, 0.88),
            width=0.5,
        )
        page.insert_text(
            pymupdf.Point(48, mediabox.height - 28),
            footer_left,
            fontsize=8,
            color=(0.4, 0.45, 0.5),
        )
        page.insert_text(
            pymupdf.Point(mediabox.width - 110, mediabox.height - 28),
            footer_right,
            fontsize=8,
            color=(0.4, 0.45, 0.5),
        )

    pdf_bytes = writer.tobytes(deflate=True)
    writer.close()
    return pdf_bytes


def _esc(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def _build_sop_html(detail: SOPVersionDetail, generated_at: str) -> str:
    sections_html = []
    for sec in sorted(detail.sections, key=lambda s: s.section_number):
        body_text = _esc(sec.content.strip()) if sec.content.strip() else "<em>No content recorded.</em>"
        body_text = body_text.replace("\n", "<br/>")
        sections_html.append(
            f"""
            <div class="section">
              <h2>{_esc(sec.section_number)}. {_esc(sec.title)}</h2>
              <p>{body_text}</p>
            </div>
            """
        )

    if detail.references:
        ref_rows = "".join(
            f"""
            <tr>
              <td>{_esc(r.title)}</td>
              <td>{_esc(r.publisher)}</td>
              <td>{_esc(r.publication_date or 'N/A')}</td>
              <td>{_esc(r.exact_location)}</td>
              <td>{_esc(r.url or 'N/A')}</td>
            </tr>
            """
            for r in detail.references
        )
        references_block = f"""
        <table>
          <thead>
            <tr>
              <th>Title</th>
              <th>Publisher</th>
              <th>Date</th>
              <th>Exact Location</th>
              <th>URL</th>
            </tr>
          </thead>
          <tbody>{ref_rows}</tbody>
        </table>
        """
    else:
        references_block = "<p><em>No external references recorded for this version.</em></p>"

    if detail.approvals:
        app_rows = "".join(
            f"""
            <tr>
              <td>{_esc(a.decided_at.strftime('%Y-%m-%d %H:%M UTC'))}</td>
              <td>{_esc(a.actor_email or str(a.actor_id or 'system'))}</td>
              <td>{_esc(a.decision)}</td>
              <td>{_esc(a.from_status.value)} &rarr; {_esc(a.to_status.value)}</td>
              <td>{_esc(a.comment)}</td>
            </tr>
            """
            for a in detail.approvals
        )
        approvals_block = f"""
        <table>
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Actor</th>
              <th>Decision</th>
              <th>Transition</th>
              <th>Comment</th>
            </tr>
          </thead>
          <tbody>{app_rows}</tbody>
        </table>
        """
    else:
        approvals_block = "<p><em>No lifecycle approval actions recorded yet.</em></p>"

    return f"""
    <html>
      <head>
        <style>
          body {{ font-family: sans-serif; font-size: 10pt; color: #1f2937; line-height: 1.45; }}
          h1 {{ font-size: 16pt; color: #0f172a; margin-bottom: 4px; }}
          h2 {{ font-size: 11.5pt; color: #1e3a5f; border-bottom: 1px solid #cbd5e1; padding-bottom: 3px; margin-top: 14px; }}
          .meta-table, table {{ width: 100%; border-collapse: collapse; margin-top: 8px; margin-bottom: 12px; font-size: 9pt; }}
          th, td {{ border: 1px solid #cbd5e1; padding: 5px 6px; text-align: left; vertical-align: top; }}
          th {{ background-color: #f1f5f9; color: #0f172a; }}
          .subtitle {{ color: #475569; font-size: 9.5pt; margin-bottom: 10px; }}
          .section {{ margin-bottom: 8px; }}
        </style>
      </head>
      <body>
        <h1>{_esc(detail.sop_code)}: {_esc(detail.title)}</h1>
        <div class="subtitle">
          Controlled Standard Operating Procedure &mdash; Exported {_esc(generated_at)}
        </div>

        <h2>Document Control Metadata</h2>
        <table class="meta-table">
          <tbody>
            <tr><th>SOP Identifier</th><td>{_esc(detail.sop_code)}</td><th>Version</th><td>{_esc(detail.version_number)}</td></tr>
            <tr><th>Status</th><td>{_esc(detail.status.value.upper())}</td><th>Owner / Department</th><td>{_esc(detail.owner_department)}</td></tr>
            <tr><th>Effective Date</th><td>{_esc(detail.effective_date or 'Unset')}</td><th>Review Date</th><td>{_esc(detail.review_date or 'Unset')}</td></tr>
            <tr><th>Published At</th><td>{_esc(detail.published_at.strftime('%Y-%m-%d %H:%M UTC') if detail.published_at else 'Not published')}</td><th>RAG Index Status</th><td>{_esc(detail.rag_index_status)}</td></tr>
            <tr><th>Change Summary</th><td colspan="3">{_esc(detail.change_summary or 'None')}</td></tr>
          </tbody>
        </table>

        <h2>Structured SOP Sections (1&ndash;14)</h2>
        {''.join(sections_html)}

        <h2>Registered Authoritative References</h2>
        {references_block}

        <h2>Revision &amp; Lifecycle Approval History</h2>
        {approvals_block}
      </body>
    </html>
    """
