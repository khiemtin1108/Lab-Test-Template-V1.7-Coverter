# -*- coding: utf-8 -*-
"""
xml_converter_core_v2.py
FINAL VERSION — includes:
- Expanded-empty containers (no self-closing tags)
- Error logging to error_log.txt
- Correct TestCategory mapping
- ECU/steps ExecutionMode handling
- HTML <p> formatting
- Pretty print with jixeditor PI
"""

import os, re, html, traceback, unicodedata
import pandas as pd
from datetime import datetime
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom import minidom
from shared_functions import get_test_type, get_full_name

# ----------------------------- Helpers -----------------------------

def text(v):
    """Return trimmed string or empty."""
    if isinstance(v, str):
        return v.strip()
    try:
        import pandas as _pd
        if _pd.isna(v):
            return ""
    except Exception:
        pass
    return "" if v is None else str(v).strip()


def add(parent, tag, val):
    """Create tag with text only when non-empty."""
    elem = SubElement(parent, tag)
    v = text(val)
    if v:
        elem.text = v
    return elem


def create_expanded_empty(parent, tag):
    """
    Force <tag></tag> instead of <tag/>.
    Achieved by adding whitespace which is later cleaned.
    """
    elem = SubElement(parent, tag)
    elem.text = " "
    return elem


def split_multi(v):
    """Split comma/semicolon separated lists."""
    s = text(v)
    if not s:
        return []

    # 1) Normalize to fold full-width forms and compatibility chars
    s = unicodedata.normalize('NFKC', s)

    # 2) Replace many comma-like/semicolon-like Unicode separators with ASCII comma
    s = re.sub(r"[\uFF0C\u201A\u060C\u1363\u1802\u1808]", ",", s)  # full-width comma, single low-9, Arabic, Ethiopic, Mongolian
    s = re.sub(r"[\u061B\u037E]", ";", s)                          # Arabic semicolon, Greek ano teleia

    # 3) Split on: comma, semicolon, pipe, newline, carriage return, or tab
    parts = re.split(r"[;,|\n\r\t]+", s)

    # 4) Trim and drop empties
    return [p.strip() for p in parts if p.strip()]


def normalize_heading_token(line: str) -> str:
    s = (line or "").strip().lower()
    if s.endswith(":"):
        s = s[:-1]
    s = re.sub(r"\s+", " ", s)
    return s


HEADING_HTML = {
    'purpose': '<p><b>Purpose</b>:</p>',
    'precondition': '<p><b>Precondition</b>:</p>',
    'test steps': '<p><b>Test Steps</b>:</p>',
}


def to_html_paragraphs(raw):
    """Convert description to HTML <p> blocks."""
    if raw is None:
        return "<html>\n<body>\n</body>\n</html>"

    lines = str(raw).splitlines()
    out = []
    for ln in lines:
        stripped = ln.strip()
        token = normalize_heading_token(stripped)

        if token in HEADING_HTML:
            out.append(HEADING_HTML[token])
            continue

        if stripped == "":
            out.append("<p></p>")
        else:
            out.append(f"<p>{html.escape(stripped)}</p>")

    return "<html>\n<body>\n" + "\n".join(out) + "\n</body>\n</html>"


# ----------------------------- Error Logging -----------------------------

def log_error(output_dir, row_index, row, exc):
    """Write errors to error_log.txt without stopping processing."""
    log_path = os.path.join(output_dir, "error_log.txt")

    with open(log_path, "a", encoding="utf-8") as f:
        f.write("\n" + "="*80 + "\n")
        f.write(f"Timestamp: {datetime.now()}\n")
        f.write(f"Row Index: {row_index}\n")

        try:
            name = row.get("Test Name") or row.get("Subject")
            f.write(f"Test Name: {name}\n")
        except Exception:
            f.write("Test Name: <unreadable>\n")

        f.write("Error:\n")
        f.write(traceback.format_exc())
        f.write("\n")


# ------------------------ Category & ReleaseType ------------------------

REL_KEYS = ["RT8", "RT6", "RT4", "RT3", "RT2"]
ENV_KEYS = [
    "CCSiL", "Labcar", "LabcarMiniTestBench", "OTB",
    "WetHiLMobil", "WetHiLTemperatureChamber"
]


def fill_environment(parent, val):
    tokens = set(split_multi(val))
    for k in ENV_KEYS:
        SubElement(parent, k).text = str(k in tokens).lower()


def fill_testcategory_and_releasetype(parent, rb_cat_val):
    # Normalize tokens: uppercase and strip spaces (so "Cat 2" works)
    raw_tokens = split_multi(rb_cat_val)
    tokens = set(t.upper().replace(" ", "") for t in raw_tokens)

    # User-facing category tokens
    cat2 = "2" in tokens
    cat3 = "3" in tokens
    cat4 = "4" in tokens
    cat5 = "5" in tokens
    regression = ("REG" in tokens) or ("REGRESSION" in tokens)

    # Backward-compat: accept RT tokens too, and reflect them into categories
    has_rt2 = "RT2" in tokens
    has_rt3 = "RT3" in tokens
    has_rt4 = "RT4" in tokens
    has_rt6 = "RT6" in tokens
    has_rt8 = "RT8" in tokens

    # If RT tokens appear, merge them into category booleans
    # (RT2 or RT3 implies Cat2, RT4->Cat3, RT6->Cat4, RT8->Cat5)
    cat2 = cat2 or has_rt2 or has_rt3
    cat3 = cat3 or has_rt4
    cat4 = cat4 or has_rt6
    cat5 = cat5 or has_rt8

    # -------------------- TestCategory --------------------
    tcat = SubElement(parent, "TestCategory")
    testcat_vals = {
        "Cat2": cat2,
        "Cat3": cat3,
        "Cat4": cat4,
        "Cat5": cat5,
        "A": False, "B": False, "C1": False, "C2": False,
        "D": False, "E": False, "P": False,
        "Regression": regression,
        "Ref": False
    }
    for k, v in testcat_vals.items():
        SubElement(tcat, k).text = str(bool(v)).lower()

    # -------------------- ReleaseType --------------------
    # Turn on RTs per category mapping
    rt_flags = {rt: False for rt in REL_KEYS}

    if cat2:
        rt_flags["RT2"] = True
        rt_flags["RT3"] = True
    if cat3:
        rt_flags["RT4"] = True
    if cat4:
        rt_flags["RT6"] = True
    if cat5:
        rt_flags["RT8"] = True

    # Also honor any explicit RT tokens the user typed (union)
    if has_rt2: rt_flags["RT2"] = True
    if has_rt3: rt_flags["RT3"] = True
    if has_rt4: rt_flags["RT4"] = True
    if has_rt6: rt_flags["RT6"] = True
    if has_rt8: rt_flags["RT8"] = True

    rtype = SubElement(parent, "ReleaseType")
    for rt in REL_KEYS:
        SubElement(rtype, rt).text = str(rt_flags[rt]).lower()

    for rt in REL_KEYS:
        # *_Reg only true if RT itself is enabled AND regression was requested
        SubElement(rtype, f"{rt}_Reg").text = str(rt_flags[rt] and regression).lower()

    SubElement(rtype, "Dev").text = "false"
    SubElement(rtype, "TEV").text = "false"


# ----------------------------- XML Builder -----------------------------

def build_xml_from_row(row):
    root = Element("TestCase", {
        "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
        "xsi:noNamespaceSchemaLocation": "http://abt-syseng.de.bosch.com/LabTests/LabTests_1.7.xsd",
    })

    # ---- General ----
    g = SubElement(root, "General")

    name = text(row.get("Test Name")) or text(row.get("Subject"))
    add(g, "Name", name)
    add(g, "FNID", row.get("RB_FNID"))
    add(g, "Feature", row.get("RB_Feature"))

    m = re.search(r"_(\d{4})(?:_|$)", name or "")
    add(g, "Test_ID", m.group(1) if m else "")
    add(g, "Purpose", text(row.get("Purpose")) or "Purpose - tbd")
    add(g, "TestSpec_Status", text(row.get("Status")))

    # Designer 
    tc = SubElement(g, "TCOWNER")

    designer = text(row.get("Designer"))

    if designer:
        add(tc, "NTUSER", designer)
        add(tc, "OWNER", get_full_name(designer))
    else:
    # Designer empty → produce empty elements (expanded)
        nt = SubElement(tc, "NTUSER")
        nt.text = " "
        ow = SubElement(tc, "OWNER")
        ow.text = " "

    #Test_Type
    if get_test_type() == "System Test":
        type_el = SubElement(g, "Type")
        rbt = SubElement(type_el, "RBTSystem")
    else:
        type_el = SubElement(g, "Type")
        rbt = SubElement(type_el, "RBTSW")       

    tenv = SubElement(rbt, "TestEnvironment")
    fill_environment(tenv, text(row.get("RB_TestEnvironment")))

    fill_testcategory_and_releasetype(g, text(row.get("RB_CAT")))

    # ---- Special containers (expanded-empty) ----

    # Requirements
    req_list = split_multi(row.get("RB_DoorsLinks"))
    if req_list:
        reqs = SubElement(g, "Requirements")
        for rid in req_list:
            add(reqs, "ID", rid)
    else:
        create_expanded_empty(g, "Requirements")

    # DNG_URLS
    dng_vals = split_multi(row.get("DNG_URLS"))
    if dng_vals:
        dng = SubElement(g, "DNG_URLS")
        for v in dng_vals:
            add(dng, "DNG_URL", v)
    else:
        create_expanded_empty(g, "DNG_URLS")

    # HardwareFeatureConfigurationLink
    hfc_val = text(row.get("HardwareFeatureConfigurationLink"))
    if hfc_val:
        hfl = SubElement(g, "HardwareFeatureConfigurationLink")
        add(hfl, "LINK", hfc_val)
    else:
        create_expanded_empty(g, "HardwareFeatureConfigurationLink")

    # RbConfigurations
    rb_conf_list = split_multi(row.get("RbConfigurations"))
    if rb_conf_list:
        rbconf = SubElement(g, "RbConfigurations")
        for c in rb_conf_list:
            add(rbconf, "RbConfiguration", c)
    else:
        create_expanded_empty(g, "RbConfigurations")

    # AutoCoverage
    auto_cov = text(row.get("RB_AutoCoverage_Links"))
    if auto_cov:
        acov = SubElement(g, "AutoCoverage")
        add(acov, "Tag", auto_cov)
    else:
        create_expanded_empty(g, "AutoCoverage")

    # ---- Execution ----
    exe = SubElement(root, "Execution")

    trd = SubElement(exe, "TestRunDefinition")
    man = SubElement(trd, "ManualDefinition")
    add(man, "Description", to_html_paragraphs(text(row.get("Description"))))

    autex = SubElement(exe, "AutomationExecution")
    entry = SubElement(autex, "Entry")
    prods = SubElement(entry, "Products")
    add(prods, "Product", row.get("RB_Product"))

    exmode = SubElement(entry, "ExecutionMode")
    exec_mode_val = text(row.get("ExecutionMode")).lower()
    rb_script = text(row.get("RB_AutomationScript"))

    if exec_mode_val == "ecu.test":
        ecu = SubElement(exmode, "ECU")
        script_name = rb_script if rb_script.lower().endswith(".pkg") else rb_script + ".pkg"
        add(ecu, "PackageFile", f"..\\TestScripts_ECUTEST\\{script_name}")

    elif exec_mode_val == "steps":
        aut = SubElement(exmode, "Automation")
        add(aut, "AutomationScript", rb_script)
        add(aut, "ScriptStatus", row.get("RB_Script_Status"))

    else:
        ecu = SubElement(exmode, "ECU")
        script_name = rb_script if rb_script.lower().endswith(".pkg") else rb_script + ".pkg"
        add(ecu, "PackageFile", f"..\\TestScripts_ECUTEST\\{script_name}")

    add(exe, "Variant", row.get("RB_Variant"))

    cond = SubElement(exe, "Conditions")
    add(cond, "Equipment", row.get("RB_Equipment"))
    add(cond, "ControlMode", row.get("RB_ControlMode"))
    add(cond, "DrivenWheels", row.get("RB_DrivenWheels"))
    add(cond, "DrivingCondition", row.get("RB_DrivingCondition"))
    add(cond, "ManeuverEnvironment", row.get("RB_ManeuverEnvironment"))
    add(cond, "SystemMode", row.get("RB_SystemMode"))
    add(cond, "IBoosterSystemMode", row.get("RB_IBoosterSystemMode"))

    # ---- Evaluation ----
    eva = SubElement(root, "Evaluation")
    trd2 = SubElement(eva, "TestRunDefinition")
    man2 = SubElement(trd2, "ManualDefinition")
    rbs = text(row.get("RubasaRule"))

    add(man2, "ExpectedResult", to_html_paragraphs(text(row.get("RB_Expected_Result"))))
    add(man2, "TestedFailureWord", row.get("RB_FTypeName_MID"))

    aeval = SubElement(man2, "AutomationEvaluation")
    add(aeval, "RubasaRule", rbs)

    for i in range(1, 6):
        kw = SubElement(man2, f"Keyword_{i}")
        add(kw, "Key", row.get(f"RB_Keyword {i}"))
        add(kw, "Value", row.get(f"RB_Keyword{i}_Value"))

    add(man2, "Testtitle", row.get("Subject"))

    # Pretty-print XML
    xml_bytes = tostring(root, encoding="utf-8")
    dom = minidom.parseString(xml_bytes)
    pretty = dom.toprettyxml(indent="\t")

    # Clean whitespace from expanded-empty tags
    pretty = pretty.replace("> \n", ">\n").replace("> </", "></")

    # Add jixeditor PI
    lines = pretty.splitlines()
    if lines and lines[0].startswith("<?xml"):
        head = [
            lines[0],
            '<?jixeditor version="3.4.0.202401101020" time="" '
            'doctype-id="de.bosch.software_tests_1.7" '
            'doctype-version="1.87.0.v202511162303"?>'
        ]
        pretty = "\n".join(head + lines[1:]) + "\n"

    return pretty


# ------------------------- Batch Processor -------------------------

def convert_excel_to_xml(input_xlsx, output_dir, sheet=None):
    if sheet:
        df = pd.read_excel(input_xlsx, sheet_name=sheet, engine="openpyxl")
    else:
        df = pd.read_excel(input_xlsx, engine="openpyxl")

    df = df.dropna(how="all")

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    outputs = []

    for idx, row in df.iterrows():
        try:
            name = text(row.get("Test Name")) or text(row.get("Subject")) or f"Row_{idx}"
            safe = re.sub(r"[^A-Za-z0-9_.\-]", "_", name)[:160] + ".xml"

            xml = build_xml_from_row(row)
            path = os.path.join(output_dir, safe)

            with open(path, "w", encoding="utf-8") as f:
                f.write(xml)

            outputs.append(path)

        except Exception as exc:
            log_error(output_dir, idx, row, exc)
            continue

    return outputs