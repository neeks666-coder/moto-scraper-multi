import asyncio, httpx, io, re
from typing import Dict, List
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from pdfminer.high_level import extract_text_to_fp
from pdfminer.layout import LAParams
from ..etl.table_extractor import extract_from_pdf_bytes

KTM_ENTRY = "https://www.ktm.com/"

async def discover_ktm_pdf_urls(limit: int = 50) -> List[str]:
    urls = []
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        r = await client.get(KTM_ENTRY)
        if r.status_code >= 400:
            return urls
        soup = BeautifulSoup(r.text, "lxml")
        for a in soup.select("a[href]"):
            href = a.get("href") or ""
            low = href.lower()
            if low.endswith(".pdf") and ("manual" in low or "handbook" in low):
                urls.append(urljoin(KTM_ENTRY, href))
            elif ("manual" in low or "handbook" in low) and "pdf" in low:
                urls.append(urljoin(KTM_ENTRY, href))
    seen = set(); out = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out[:limit]

async def parse_ktm_pdf(url: str, tables: bool = True) -> Dict:
    async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
        r = await client.get(url)
        r.raise_for_status()
        pdf_bytes = r.content
    if tables:
        out = extract_from_pdf_bytes(pdf_bytes)
    else:
        txt_io = io.BytesIO(pdf_bytes); out_io = io.StringIO()
        extract_text_to_fp(txt_io, out_io, laparams=LAParams(line_margin=0.2, word_margin=0.1))
        out = {"fluids":{}, "tyres":{}, "electrical":{}, "torque_common":{}}
    out["audit"] = {"source_citation":"KTM Owner/Handbook PDF","source_url":url,"source_page":"PDF"}
    return out
