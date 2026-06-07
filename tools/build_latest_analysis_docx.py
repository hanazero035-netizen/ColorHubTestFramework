from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import re
import xml.sax.saxutils as saxutils


ROOT_DIR = Path(__file__).resolve().parents[1]
SOURCE_MD = ROOT_DIR / "docs" / "latest_test_points_analysis.md"
OUTPUT_DOCX = ROOT_DIR / "docs" / "latest_test_points_analysis.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def esc(text) -> str:
    return saxutils.escape("" if text is None else str(text), {'"': "&quot;"})


def split_table_row(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def is_table_separator(line: str) -> bool:
    cells = split_table_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell or "") for cell in cells)


def is_table_start(lines: list[str], index: int) -> bool:
    return (
        index + 1 < len(lines)
        and lines[index].strip().startswith("|")
        and lines[index + 1].strip().startswith("|")
        and is_table_separator(lines[index + 1])
    )


def run_xml(text: str, *, bold: bool = False, code: bool = False) -> str:
    if text == "":
        return ""
    font = "Consolas" if code else "Times New Roman"
    east_asia = "Consolas" if code else "宋体"
    props = [
        f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{east_asia}"/>',
        '<w:sz w:val="21"/>' if code else '<w:sz w:val="24"/>',
    ]
    if bold:
        props.append("<w:b/>")
    if code:
        props.append('<w:color w:val="333333"/>')
    preserve = ' xml:space="preserve"' if text[:1].isspace() or text[-1:].isspace() else ""
    return f"<w:r><w:rPr>{''.join(props)}</w:rPr><w:t{preserve}>{esc(text)}</w:t></w:r>"


def inline_runs(text: str, *, bold: bool = False) -> str:
    parts = re.split(r"(`[^`]+`)", text)
    runs = []
    for part in parts:
        if not part:
            continue
        if part.startswith("`") and part.endswith("`"):
            runs.append(run_xml(part[1:-1], code=True))
        else:
            runs.append(run_xml(part, bold=bold))
    return "".join(runs)


def para_xml(text: str = "", *, style: str | None = None, bold: bool = False, code: bool = False) -> str:
    ppr = []
    if style:
        ppr.append(f'<w:pStyle w:val="{style}"/>')
    if code:
        ppr.append(
            '<w:spacing w:before="60" w:after="60"/>'
            '<w:shd w:fill="F6F7F9"/>'
        )
    else:
        ppr.append('<w:spacing w:line="360" w:lineRule="auto"/>')
    ppr_xml = f"<w:pPr>{''.join(ppr)}</w:pPr>"
    if code:
        runs = run_xml(text, code=True)
    else:
        runs = inline_runs(text, bold=bold)
    return f"<w:p>{ppr_xml}{runs}</w:p>"


def heading_xml(text: str, level: int) -> str:
    style = "Heading1" if level == 1 else "Heading2" if level == 2 else "Heading3"
    return para_xml(text, style=style)


def table_xml(rows: list[list[str]], aligns: list[str]) -> str:
    if not rows:
        return ""
    column_count = max(len(row) for row in rows)
    width = max(1200, int(9000 / max(1, column_count)))
    grid = "".join(f'<w:gridCol w:w="{width}"/>' for _ in range(column_count))
    trs = []
    for row_index, row in enumerate(rows):
        cells = []
        for col_index in range(column_count):
            text = row[col_index] if col_index < len(row) else ""
            align = aligns[col_index] if col_index < len(aligns) else "left"
            jc = "center" if align in ("center", "right") or re.fullmatch(r"[\d.]+%?|[\d.]+s|0", text) else "left"
            shading = '<w:shd w:fill="EDEFF3"/>' if row_index == 0 else ""
            bold = row_index == 0
            cell = (
                "<w:tc>"
                "<w:tcPr>"
                f'<w:tcW w:w="{width}" w:type="dxa"/>'
                f"{shading}"
                '<w:vAlign w:val="top"/>'
                "</w:tcPr>"
                f"<w:p><w:pPr><w:jc w:val=\"{jc}\"/></w:pPr>{inline_runs(text, bold=bold)}</w:p>"
                "</w:tc>"
            )
            cells.append(cell)
        trs.append(f"<w:tr>{''.join(cells)}</w:tr>")

    borders = (
        '<w:tblBorders>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="BFBFBF"/>'
        '<w:left w:val="single" w:sz="6" w:space="0" w:color="BFBFBF"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="BFBFBF"/>'
        '<w:right w:val="single" w:sz="6" w:space="0" w:color="BFBFBF"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
        '</w:tblBorders>'
    )
    props = (
        "<w:tblPr>"
        '<w:tblStyle w:val="TableGrid"/>'
        '<w:tblW w:w="0" w:type="auto"/>'
        '<w:tblCellMar>'
        '<w:top w:w="80" w:type="dxa"/>'
        '<w:left w:w="80" w:type="dxa"/>'
        '<w:bottom w:w="80" w:type="dxa"/>'
        '<w:right w:w="80" w:type="dxa"/>'
        '</w:tblCellMar>'
        f"{borders}"
        "</w:tblPr>"
    )
    return f"<w:tbl>{props}<w:tblGrid>{grid}</w:tblGrid>{''.join(trs)}</w:tbl>"


def parse_markdown(md_text: str) -> list[str]:
    lines = md_text.splitlines()
    blocks = []
    i = 0
    in_code = False
    code_lines = []
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            if in_code:
                blocks.append(para_xml("\n".join(code_lines), code=True))
                code_lines = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue

        if in_code:
            code_lines.append(line)
            i += 1
            continue

        if not stripped:
            i += 1
            continue

        if is_table_start(lines, i):
            header = split_table_row(lines[i])
            separator = split_table_row(lines[i + 1])
            aligns = []
            for cell in separator:
                if cell.startswith(":") and cell.endswith(":"):
                    aligns.append("center")
                elif cell.endswith(":"):
                    aligns.append("right")
                else:
                    aligns.append("left")
            rows = [header]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(split_table_row(lines[i]))
                i += 1
            blocks.append(table_xml(rows, aligns))
            continue

        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            text = stripped[level:].strip()
            blocks.append(heading_xml(text, level))
            i += 1
            continue

        if stripped.startswith("- "):
            blocks.append(para_xml("• " + stripped[2:]))
            i += 1
            continue

        blocks.append(para_xml(stripped))
        i += 1

    if code_lines:
        blocks.append(para_xml("\n".join(code_lines), code=True))
    return blocks


def styles_xml() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="{W_NS}">
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:qFormat/>
    <w:rPr>
      <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="宋体"/>
      <w:sz w:val="24"/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:spacing w:before="240" w:after="120"/></w:pPr>
    <w:rPr>
      <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="黑体"/>
      <w:b/>
      <w:sz w:val="32"/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:spacing w:before="200" w:after="100"/></w:pPr>
    <w:rPr>
      <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="黑体"/>
      <w:b/>
      <w:sz w:val="28"/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading3">
    <w:name w:val="heading 3"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr><w:spacing w:before="160" w:after="80"/></w:pPr>
    <w:rPr>
      <w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="黑体"/>
      <w:b/>
      <w:sz w:val="24"/>
    </w:rPr>
  </w:style>
  <w:style w:type="table" w:styleId="TableGrid">
    <w:name w:val="Table Grid"/>
    <w:tblPr>
      <w:tblBorders>
        <w:top w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>
        <w:left w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>
        <w:bottom w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>
        <w:right w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>
        <w:insideH w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>
        <w:insideV w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>
      </w:tblBorders>
    </w:tblPr>
  </w:style>
</w:styles>
"""


def document_xml(body_blocks: list[str]) -> str:
    sect = (
        '<w:sectPr>'
        '<w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>'
        '</w:sectPr>'
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}">
  <w:body>
    {''.join(body_blocks)}
    {sect}
  </w:body>
</w:document>
"""


def write_docx(source: Path, output: Path) -> None:
    md_text = source.read_text(encoding="utf-8")
    blocks = parse_markdown(md_text)
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED) as docx:
        docx.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>
""",
        )
        docx.writestr(
            "_rels/.rels",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>
""",
        )
        docx.writestr("word/document.xml", document_xml(blocks))
        docx.writestr("word/styles.xml", styles_xml())


def main() -> int:
    write_docx(SOURCE_MD, OUTPUT_DOCX)
    print(OUTPUT_DOCX)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
