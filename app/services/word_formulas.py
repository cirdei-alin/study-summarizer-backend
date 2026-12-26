from docx.oxml import OxmlElement

MATH = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
ACCENTS = {
    "\u20d7": r"\vec",  # săgeată, pentru vectori
    "\u0302": r"\hat",
    "\u0303": r"\tilde",
    "\u0307": r"\dot",
    "\u0308": r"\ddot",
}
SPECIAL_CHARACTERS = str.maketrans({c: f"\\{c}" for c in "%#&_{}$"})


def replace_formulas_with_text(document) -> None:
    """Înlocuiește fiecare formulă Word cu un text de forma $$...$$."""
    for formula in list(document.element.body.iter(f"{MATH}oMath")):
        run = OxmlElement("w:r")
        text = OxmlElement("w:t")
        text.text = f"$${to_latex(formula).strip()}$$"
        run.append(text)

        parent = formula.getparent()
        # O formulă pusă singură pe rând este învelită în oMathPara.
        target = parent if parent.tag == f"{MATH}oMathPara" else formula
        target.addprevious(run)
        parent.remove(formula)


def to_latex(node) -> str:
    kind = str(node.tag).removeprefix(MATH)

    def part(name: str) -> str:
        child = node.find(f"{MATH}{name}")
        return "" if child is None else to_latex(child)

    def setting(name: str, default: str) -> str:
        value = node.find(f"{MATH}{kind}Pr/{MATH}{name}")
        return default if value is None else value.get(f"{MATH}val", "")

    if kind == "t":
        return (node.text or "").replace("\u200b", "").translate(SPECIAL_CHARACTERS)
    if kind == "f" and setting("type", "bar") == "noBar":  # combinări
        return rf"{{{part('num')} \atop {part('den')}}}"
    if kind == "f":
        return rf"\frac{{{part('num')}}}{{{part('den')}}}"
    if kind == "sSup":
        return f"{{{part('e')}}}^{{{part('sup')}}}"
    if kind == "sSub":
        return f"{{{part('e')}}}_{{{part('sub')}}}"
    if kind == "sSubSup":
        return f"{{{part('e')}}}_{{{part('sub')}}}^{{{part('sup')}}}"
    if kind == "limLow":
        return f"{{{part('e')}}}_{{{part('lim')}}}"
    if kind == "func":  # sin x, lim x
        return rf"{part('fName')}\ {part('e')}"
    if kind == "acc":  # semn deasupra: vector, medie, derivată
        accent = ACCENTS.get(setting("chr", "\u0302"), r"\overline")
        return f"{accent}{{{part('e')}}}"
    if kind == "bar":
        return rf"\overline{{{part('e')}}}"
    if kind == "rad":
        return rf"\sqrt[{part('deg')}]{{{part('e')}}}"
    if kind == "nary":
        symbol = setting("chr", "∫")
        return f"{symbol}_{{{part('sub')}}}^{{{part('sup')}}}{{{part('e')}}}"
    if kind == "d":
        content = ",".join(to_latex(child) for child in node.findall(f"{MATH}e"))
        left = setting("begChr", "(").translate(SPECIAL_CHARACTERS) or "."
        right = setting("endChr", ")").translate(SPECIAL_CHARACTERS) or "."
        return rf"\left{left}{content}\right{right}"
    if kind == "m":
        rows = [
            " & ".join(to_latex(cell) for cell in row.findall(f"{MATH}e"))
            for row in node.findall(f"{MATH}mr")
        ]
        return rf"\begin{{matrix}}{r' \\ '.join(rows)}\end{{matrix}}"

    # Orice alt element: păstrăm simbolurile din el, ca formula să nu se piardă.
    return "".join(to_latex(child) for child in node)
