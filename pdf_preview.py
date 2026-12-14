"""PDF page rendering and interactive preview component backed by PyMuPDF."""

import base64
from pathlib import Path

import fitz  # PyMuPDF
import streamlit as st
import streamlit.components.v1 as components


def render_pdf_page_png(pdf_path: Path, page_index: int, zoom: float = 1.0) -> bytes:
    """Render a 0-based PDF page to PNG bytes at the requested zoom factor."""
    doc = fitz.open(str(pdf_path))
    try:
        if page_index < 0 or page_index >= len(doc):
            raise IndexError(f"Page index {page_index} out of range for {len(doc)} pages.")
        page = doc[page_index]
        scale = (150.0 / 72.0) * zoom
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        return pix.tobytes("png")
    finally:
        doc.close()


def render_pdf_preview_ui(
    pdf_path: Path,
    download_filename: str,
    on_back_to_edit=None,
    key_prefix: str = "preview",
) -> None:
    """Display interactive 2-page PDF preview with Prev/Next, Zoom In/Out, Download, Print, and Back."""
    if not pdf_path.exists():
        st.error("PDF file could not be found.")
        return

    pdf_bytes = pdf_path.read_bytes()
    clean_name = download_filename.strip() or "worker_cv"
    if not clean_name.lower().endswith(".pdf"):
        clean_name = f"{clean_name}.pdf"

    page_state_key = f"{key_prefix}_page_idx"
    zoom_state_key = f"{key_prefix}_zoom"
    view_both_key = f"{key_prefix}_view_both"
    if page_state_key not in st.session_state:
        st.session_state[page_state_key] = 0
    if zoom_state_key not in st.session_state:
        st.session_state[zoom_state_key] = 1.0
    if view_both_key not in st.session_state:
        st.session_state[view_both_key] = False

    # Control bar: Prev, Next, Zoom Out, Zoom In, View Both, Download, Print, Back to Edit
    c1, c2, c3, c4, c5, c6, c7, c8 = st.columns([1.0, 1.0, 0.9, 0.9, 1.0, 1.3, 1.0, 1.1])
    with c1:
        if st.button("Prev Page", use_container_width=True, disabled=st.session_state[page_state_key] == 0, key=f"{key_prefix}_prev"):
            st.session_state[page_state_key] = 0
            st.session_state[view_both_key] = False
            st.rerun()
    with c2:
        if st.button("Next Page", use_container_width=True, disabled=st.session_state[page_state_key] == 1, key=f"{key_prefix}_next"):
            st.session_state[page_state_key] = 1
            st.session_state[view_both_key] = False
            st.rerun()
    with c3:
        if st.button("Zoom Out", use_container_width=True, disabled=st.session_state[zoom_state_key] <= 0.6, key=f"{key_prefix}_zout"):
            st.session_state[zoom_state_key] = round(max(0.6, st.session_state[zoom_state_key] - 0.2), 2)
            st.rerun()
    with c4:
        if st.button("Zoom In", use_container_width=True, disabled=st.session_state[zoom_state_key] >= 1.6, key=f"{key_prefix}_zin"):
            st.session_state[zoom_state_key] = round(min(1.6, st.session_state[zoom_state_key] + 0.2), 2)
            st.rerun()
    with c5:
        both_lbl = "Single Page" if st.session_state[view_both_key] else "Both Pages"
        if st.button(both_lbl, use_container_width=True, key=f"{key_prefix}_both"):
            st.session_state[view_both_key] = not st.session_state[view_both_key]
            st.rerun()
    with c6:
        st.download_button(
            "Download PDF",
            data=pdf_bytes,
            file_name=clean_name,
            mime="application/pdf",
            type="primary",
            use_container_width=True,
            key=f"{key_prefix}_dl",
        )
    with c7:
        if st.button("Print PDF", use_container_width=True, key=f"{key_prefix}_print"):
            b64 = base64.b64encode(pdf_bytes).decode("ascii")
            components.html(
                f"""
                <script>
                (function() {{
                    const byteChars = atob("{b64}");
                    const byteNums = new Array(byteChars.length);
                    for (let i = 0; i < byteChars.length; i++) {{
                        byteNums[i] = byteChars.charCodeAt(i);
                    }}
                    const blob = new Blob([new Uint8Array(byteNums)], {{ type: "application/pdf" }});
                    const url = URL.createObjectURL(blob);
                    const w = window.open(url, "_blank");
                    if (w) {{
                        w.onload = function() {{ w.print(); }};
                    }}
                }})();
                </script>
                """,
                height=0,
            )
    with c8:
        if on_back_to_edit is not None:
            if st.button("Back to Edit", use_container_width=True, key=f"{key_prefix}_back"):
                on_back_to_edit()

    zoom = st.session_state[zoom_state_key]
    width_px = int(595 * zoom)

    if st.session_state[view_both_key]:
        st.caption(f"Showing **Both Pages (Page 1 & Page 2 of 2)** · Zoom: {int(zoom*100)}%")
        col_p1, col_p2 = st.columns(2)
        with col_p1:
            st.image(render_pdf_page_png(pdf_path, 0, zoom=zoom), use_container_width=True, caption="Page 1 of 2")
        with col_p2:
            st.image(render_pdf_page_png(pdf_path, 1, zoom=zoom), use_container_width=True, caption="Page 2 of 2")
    else:
        cur_page = st.session_state[page_state_key]
        st.caption(f"Showing **Page {cur_page + 1} of 2** · Zoom: {int(zoom*100)}% (Actual A4 PDF)")
        png_bytes = render_pdf_page_png(pdf_path, cur_page, zoom=zoom)
        st.image(png_bytes, width=width_px, caption=f"Page {cur_page + 1} of 2")
