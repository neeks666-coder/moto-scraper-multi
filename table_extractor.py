import io, re, pdfplumber
from typing import Dict, List, Tuple, Optional

PSI_TO_KPA = 6.894757
QT_TO_L = 0.946353

def _to_float(s: str) -> Optional[float]:
    if s is None: return None
    s = s.strip().lower().replace(",", ".")
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group(0)) if m else None

def _norm_capacity(val: float, unit: str) -> Optional[float]:
    if val is None: return None
    u = (unit or "").lower()
    if u in {"l","litre","liter","liters","litres"}: return val
    if u in {"qt","quart","quarts"}: return round(val * QT_TO_L, 2)
    return None

def _norm_pressure_kpa(val: float, unit: str) -> Optional[float]:
    if val is None: return None
    u = (unit or "").lower()
    if u == "kpa": return val
    if u == "psi": return round(val * PSI_TO_KPA, 1)
    return None

def _norm_torque_nm(val: float, unit: str) -> Optional[float]:
    if val is None: return None
    u = (unit or "").lower()
    if u in {"nm","n·m","n-m"}: return val
    if u in {"kgf·m","kgfm"}: return round(val * 9.80665, 1)
    if u in {"lb·ft","lb-ft","ft·lbf","ft-lb","ft·lb"}: return round(val * 1.35581795, 1)
    return None

_OIL_RE = re.compile(r"\boil\b|engine oil|motor oil|sae\s*\d+w[-/ ]?\d+", re.I)
_COOLANT_RE = re.compile(r"\bcoolant\b|ethylene.*glycol|silicate[- ]?free|g\d+", re.I)
_BRAKE_FLUID_RE = re.compile(r"\bbrake\s*fluid\b|dot\s*(3|4|5\.1)", re.I)

_TYRE_RE = re.compile(r"\b(tyre|tire)\b", re.I)
_SIZE_RE = re.compile(r"(1\d{2})\s*/\s*(\d{2})\s*[- ]?r?\s*(\d{2})", re.I)
_PRESS_RE = re.compile(r"(front|rear).{0,10}(?:pressure)", re.I)

_SPARK_RE = re.compile(r"\bspark\s*plug\b", re.I)
_GAP_RE = re.compile(r"\bgap\b|\belectrode gap\b", re.I)
_BATT_RE = re.compile(r"\bbattery\b", re.I)

_TORQUE_RE = re.compile(r"(tightening|torque|Nm|N·m|lb[- ]?ft|ft[- ]?lb|kgf·m)", re.I)
_AXLE_FRONT_RE = re.compile(r"front\s+(axle|wheel)", re.I)
_AXLE_REAR_RE  = re.compile(r"rear\s+(axle|wheel|bolts?)", re.I)
_SUMP_RE       = re.compile(r"(oil\s+drain|sump\s+plug)", re.I)
_SPARK_TQ_RE   = re.compile(r"\bspark\s*plug\b", re.I)

def extract_from_pdf_bytes(pdf_bytes: bytes) -> Dict:
    out = {
        "fluids": {"oil_grade": None, "oil_capacity_l": None,
                   "coolant_type": None, "coolant_capacity_l": None,
                   "brake_fluid": None},
        "tyres": {"front_size": None, "rear_size": None,
                  "front_pressure_kpa": None, "rear_pressure_kpa": None},
        "electrical": {"spark_plug_code": None, "spark_plug_gap_mm": None, "battery_code": None},
        "torque_common": {"axle_front_nm": None, "axle_rear_nm": None,
                          "sump_plug_nm": None, "spark_plug_nm": None}
    }
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables() or []:
                _consume_table(table, out)
    return out

def _consume_table(table: List[List[str]], out: Dict) -> None:
    if not table: return
    rows = [[(c or "").strip() for c in row] for row in table if any((c or "").strip() for c in row)]
    for row in rows:
        joined = " | ".join(row)

        if _OIL_RE.search(joined):
            m = re.search(r"(sae\s*\d+w[-/ ]?\d+|10w[-/ ]?40|15w[-/ ]?50|5w[-/ ]?40)", joined, re.I)
            if m and not out["fluids"]["oil_grade"]:
                out["fluids"]["oil_grade"] = re.sub(r"\s+", "", m.group(1).upper())
            cap_val, cap_unit = _grab_value_unit(joined, prefer=("l","liter","litre","qt","quart"))
            cap_norm = _norm_capacity(cap_val, cap_unit)
            if cap_norm and (not out["fluids"]["oil_capacity_l"] or cap_norm > out["fluids"]["oil_capacity_l"]*0.9):
                out["fluids"]["oil_capacity_l"] = cap_norm

        if _COOLANT_RE.search(joined):
            m = re.search(r"(ethylene.*glycol|silicate[- ]?free|g\d+|bmw|honda|ktm).*coolant", joined, re.I)
            if m and not out["fluids"]["coolant_type"]:
                out["fluids"]["coolant_type"] = m.group(1).strip()
            cap_val, cap_unit = _grab_value_unit(joined, prefer=("l","liter","litre","qt","quart"))
            cap_norm = _norm_capacity(cap_val, cap_unit)
            if cap_norm and (not out["fluids"]["coolant_capacity_l"] or cap_norm > out["fluids"]["coolant_capacity_l"]*0.9):
                out["fluids"]["coolant_capacity_l"] = cap_norm

        if _BRAKE_FLUID_RE.search(joined) and not out["fluids"]["brake_fluid"]:
            m = re.search(r"dot\s*(3|4|5\.1)", joined, re.I)
            if m: out["fluids"]["brake_fluid"] = f"DOT {m.group(1)}".upper()

        if _TYRE_RE.search(joined) or _SIZE_RE.search(joined):
            fs = _find_first(_SIZE_RE, joined); rs = _find_last(_SIZE_RE, joined)
            if fs and not out["tyres"]["front_size"]: out["tyres"]["front_size"] = fs.replace(" ", "")
            if rs and not out["tyres"]["rear_size"]: out["tyres"]["rear_size"] = rs.replace(" ", "")
            if re.search(r"front.{0,10}pressure", joined, re.I):
                fval, funit = _grab_value_unit(joined, anchor="front", prefer=("kpa","psi"))
                fk = _norm_pressure_kpa(fval, funit)
                if fk and not out["tyres"]["front_pressure_kpa"]: out["tyres"]["front_pressure_kpa"] = fk
            if re.search(r"rear.{0,10}pressure", joined, re.I):
                rval, runit = _grab_value_unit(joined, anchor="rear", prefer=("kpa","psi"))
                rk = _norm_pressure_kpa(rval, runit)
                if rk and not out["tyres"]["rear_pressure_kpa"]: out["tyres"]["rear_pressure_kpa"] = rk

        if _SPARK_RE.search(joined):
            m = re.search(r"(ngk|denso|champion|bmw)\s*([a-z0-9.\-]+)", joined, re.I)
            if m and not out["electrical"]["spark_plug_code"]:
                out["electrical"]["spark_plug_code"] = f"{m.group(1).upper()} {m.group(2).upper()}"
            if _GAP_RE.search(joined):
                gval, gunit = _grab_value_unit(joined, prefer=("mm",))
                if gval and (gunit or "").lower()=="mm" and not out["electrical"]["spark_plug_gap_mm"]:
                    out["electrical"]["spark_plug_gap_mm"] = round(gval, 2)
        if re.search(r"\bbattery\b", joined, re.I) and not out["electrical"]["battery_code"]:
            m = re.search(r"\b(YT[A-Z0-9\-]+|YTX[A-Z0-9\-]+|AGM|GEL|LiFePO4)\b", joined, re.I)
            if m: out["electrical"]["battery_code"] = m.group(1).upper()

        if re.search(_TORQUE_RE, joined):
            val, unit = _grab_value_unit(joined, prefer=("nm","lb-ft","ft-lb","kgf·m","kgfm"))
            nm = _norm_torque_nm(val, unit) if unit else None
            if nm:
                if _AXLE_FRONT_RE.search(joined) and not out["torque_common"]["axle_front_nm"]:
                    out["torque_common"]["axle_front_nm"] = nm
                if _AXLE_REAR_RE.search(joined) and not out["torque_common"]["axle_rear_nm"]:
                    out["torque_common"]["axle_rear_nm"] = nm
                if _SUMP_RE.search(joined) and not out["torque_common"]["sump_plug_nm"]:
                    out["torque_common"]["sump_plug_nm"] = nm
                if _SPARK_TQ_RE.search(joined) and not out["torque_common"]["spark_plug_nm"]:
                    out["torque_common"]["spark_plug_nm"] = nm

def _find_first(rx: re.Pattern, s: str) -> Optional[str]:
    m = rx.search(s)
    return m.group(0) if m else None

def _find_last(rx: re.Pattern, s: str) -> Optional[str]:
    last = None
    for m in rx.finditer(s):
        last = m.group(0)
    return last

def _grab_value_unit(s: str, anchor: Optional[str]=None, prefer: Tuple[str,...]=()) -> Tuple[Optional[float], Optional[str]]:
    context = s
    if anchor:
        m = re.search(anchor + r".{0,40}", s, re.I)
        if m: context = m.group(0)
    for u in prefer:
        rx = re.compile(rf"(-?\d+(?:\.\d+)?)\s*{re.escape(u)}", re.I)
        m = rx.search(context)
        if m: return _to_float(m.group(1)), u
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*(l|liter|litre|qt|quart|kpa|psi|nm|n·m|lb[- ]?ft|ft[- ]?lb|kgf·m|kgfm)\b", context, re.I)
    if m: return _to_float(m.group(1)), m.group(2)
    return None, None
