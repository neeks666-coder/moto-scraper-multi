import json, asyncio
from pathlib import Path
import typer, yaml
from rich import print
from .etl.logger import log
from .etl.pipeline import build_record
from .storage.sqlite_store import connect, insert_records
from .brands import bmw as bmw_brand
from .brands import honda as honda_brand
from .brands import ktm as ktm_brand

app = typer.Typer(add_completion=False)

@app.command()
def discover(brand: str, limit: int = typer.Option(10), out: str = typer.Option("./out/discovery.json")):
    items = [{"make": brand.title(), "model": f"Sample {i}", "year": 2000+i, "variant":"Base"} for i in range(limit)]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(items, indent=2))
    log.info(f"Wrote discovery list to {out}")

@app.command()
def scrape(brand: str,
           limit: int = typer.Option(5),
           out: str = typer.Option("./out/records.jsonl"),
           tables: bool = typer.Option(True, help="Use table extractor if available")):
    root = Path(__file__).resolve().parent
    schema = json.loads(root.joinpath("schemas/quickref.schema.json").read_text())
    validators_cfg = yaml.safe_load(root.joinpath("config/validators.yaml").read_text())

    records = []

    b = brand.lower()
    if b == "bmw":
        pdfs = asyncio.run(bmw_brand.discover_bmw_pdf_urls(limit=limit))
        for i, pdf_url in enumerate(pdfs):
            seed = {"make": "BMW", "model": f"Discovered-{i+1}", "year": 0, "variant": "RiderManual"}
            extracted = asyncio.run(bmw_brand.parse_bmw_pdf(pdf_url, tables=tables))
            rec, errs = build_record(seed, extracted, validators_cfg, schema)
            if errs: log.warn(f"Validation errors for {pdf_url}: {errs}")
            records.append(rec)
    elif b == "honda":
        pdfs = asyncio.run(honda_brand.discover_honda_pdf_urls(limit=limit))
        for i, pdf_url in enumerate(pdfs):
            seed = {"make": "Honda", "model": f"Discovered-{i+1}", "year": 0, "variant": "OwnersManual"}
            extracted = asyncio.run(honda_brand.parse_honda_pdf(pdf_url, tables=tables))
            rec, errs = build_record(seed, extracted, validators_cfg, schema)
            if errs: log.warn(f"Validation errors for {pdf_url}: {errs}")
            records.append(rec)
    elif b == "ktm":
        pdfs = asyncio.run(ktm_brand.discover_ktm_pdf_urls(limit=limit))
        for i, pdf_url in enumerate(pdfs):
            seed = {"make": "KTM", "model": f"Discovered-{i+1}", "year": 0, "variant": "Handbook"}
            extracted = asyncio.run(ktm_brand.parse_ktm_pdf(pdf_url, tables=tables))
            rec, errs = build_record(seed, extracted, validators_cfg, schema)
            if errs: log.warn(f"Validation errors for {pdf_url}: {errs}")
            records.append(rec)
    else:
        # demo (offline)
        seeds = [{"make": brand.title(), "model": f"Demo {i}", "year": 2010+i, "variant":"Base"} for i in range(limit)]
        extracted_list = [{
            "fluids": {"oil_grade":"10W-40","oil_capacity_l":3.2,"coolant_type":"EG","coolant_capacity_l":2.1,"brake_fluid":"DOT 4"},
            "tyres": {"front_size":"120/70-17","rear_size":"180/55-17","front_pressure_kpa":220,"rear_pressure_kpa":250},
            "electrical": {"spark_plug_code":"CR9E","spark_plug_gap_mm":0.8,"battery_code":"YTX9-BS"},
            "torque_common": {"axle_front_nm":60,"axle_rear_nm":100,"sump_plug_nm":30,"spark_plug_nm":18},
            "audit": {"source_citation":"Owner's manual","source_url":"https://example.com/manual.pdf"}
        } for _ in seeds]
        for seed, extr in zip(seeds, extracted_list):
            rec, errs = build_record(seed, extr, validators_cfg, schema)
            if errs: log.warn(f"Validation errors: {errs}")
            records.append(rec)

    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with Path(out).open("w") as f:
        for rec in records:
            f.write(json.dumps(rec, separators=(',',':')) + "\n")
    log.info(f"Wrote {len(records)} records to {out}")

@app.command()
def load(db: str, _in: str):
    from .storage.sqlite_store import connect, insert_records
    conn = connect(db)
    records = [json.loads(line) for line in Path(_in).read_text().splitlines() if line.strip()]
    insert_records(conn, records)
    log.info(f"Loaded {len(records)} records into {db}")

if __name__ == "__main__":
    app()
