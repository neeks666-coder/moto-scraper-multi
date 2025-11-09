import asyncio, httpx, io
from typing import Dict, List
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from pdfminer.high_level import extract_text_to_fp
from pdfminer.layout import LAParams
from ..etl.table_extractor import extract_from_pdf_bytes

BMW_ENTRY = "https://manuals.bmw-motorrad.com/en/rider-manual"

async def discover_bmw_pdf_urls(limit: int = 50) -> List[str]:
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        r = await client.get(BMW_ENTRY)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "lxml")
        links = []
        for a in soup.select("a[href*='PDF/']"):
            href = a.get("href") or ""
            if href.lower().endswith(".pdf"):
                links.append(urljoin(BMW_ENTRY, href))
        return links[:limit]

async def parse_bmw_pdf(url: str, tables: bool = True) -> Dict:
    async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
        r = await client.get(url)
        r.raise_for_status()
        pdf_bytes = r.content
    if tables:
        out = extract_from_pdf_bytes(pdf_bytes)
    else:
        # simple text fallback
        txt_io = io.BytesIO(pdf_bytes); out_io = io.StringIO()
        extract_text_to_fp(txt_io, out_io, laparams=LAParams(line_margin=0.2, word_margin=0.1))
        out = {"fluids":{}, "tyres":{}, "electrical":{}, "torque_common":{}}
    out["audit"] = {"source_citation":"BMW Motorrad Rider’s Manual","source_url":url,"source_page":"PDF"}
    return out
