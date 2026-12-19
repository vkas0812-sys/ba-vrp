#!/usr/bin/env python3
"""Generate double-blind submission .tex packages and standalone Title Pages.

Outputs inside ./submission/:
  - 01_CAIE_Elsevier_Sample_BlindSubmission.tex  + 01_CAIE_Elsevier_Sample_TitlePage.tex
  - 02_ESWA_Elsevier_Sample_BlindSubmission.tex  + 02_ESWA_Elsevier_Sample_TitlePage.tex
  - 03_JIPE_TaylorFrancis_Sample_BlindSubmission.tex + 03_JIPE_TaylorFrancis_Sample_TitlePage.tex
"""

from __future__ import annotations

import pathlib
import re


AUTHOR_NAME = "Vuong Kha Anh Son"
AUTHOR_AFFIL_1 = "Department of Industrial Systems Engineering, International University, Ho Chi Minh City, Vietnam"
AUTHOR_AFFIL_2 = "Vietnam National University Ho Chi Minh City, Ho Chi Minh City, Vietnam"
AUTHOR_EMAIL = "sonvka@hcmiu.edu.vn"
AUTHOR_ORCID = "0000-0000-0000-0000"
REPO_ID = "vkas0812-sys/ba-vrp"


def strip_macro_calls(tex: str, macro: str) -> str:
    """Remove all calls of \\macro[opt]{...}[opt] using balanced-brace scanning."""
    pattern = re.compile(rf"\\{macro}(?=\[|\{{)")
    out: list[str] = []
    pos = 0
    while True:
        m = pattern.search(tex, pos)
        if not m:
            out.append(tex[pos:])
            break
        out.append(tex[pos : m.start()])
        i = m.end()
        # Consume sequences of [...] and {...} arguments belonging to this macro
        while i < len(tex):
            if tex[i] in " \t":
                i += 1
                continue
            if tex[i] == "[":
                depth = 1
                i += 1
                while i < len(tex) and depth > 0:
                    if tex[i] == "[":
                        depth += 1
                    elif tex[i] == "]":
                        depth -= 1
                    i += 1
            elif tex[i] == "{":
                depth = 1
                i += 1
                while i < len(tex) and depth > 0:
                    if tex[i] == "\\" and i + 1 < len(tex):
                        i += 2
                        continue
                    if tex[i] == "{":
                        depth += 1
                    elif tex[i] == "}":
                        depth -= 1
                    i += 1
            else:
                break
        if i < len(tex) and tex[i] == "\n":
            i += 1
        pos = i
    return "".join(out)


def shift_graphicspath(tex: str) -> str:
    tag = "\\graphicspath{"
    pos = tex.find(tag)
    if pos == -1:
        return tex
    start_inner = pos + len(tag)
    depth = 1
    i = start_inner
    while i < len(tex) and depth > 0:
        if tex[i] == "{":
            depth += 1
        elif tex[i] == "}":
            depth -= 1
        i += 1
    if depth != 0:
        return tex
    inner = tex[start_inner : i - 1]

    def _repl_entry(em: re.Match[str]) -> str:
        p = em.group(1).strip()
        if p == "./":
            return "{../}"
        if p.startswith("./"):
            return "{../" + p[2:] + "}"
        if not p.startswith("/"):
            return "{../" + p + "}"
        return "{" + p + "}"

    shifted_inner = re.sub(r"\{([^}]+)\}", _repl_entry, inner)
    return tex[:start_inner] + shifted_inner + tex[i - 1 :]


def extract_title(tex: str, journal_id: str) -> str:
    if journal_id in ("caie", "eswa"):
        m = re.search(r"\\title(?:\[[^\]]*\])?\{(.*?)\}", tex, flags=re.S)
        return m.group(1).strip() if m else "Untitled Manuscript"
    m = re.search(r"ARTICLE\}\s*.*?\{\\sffamily\\bfseries\\Large[^\n]*\n(.*?)\\par\}", tex, flags=re.S)
    return m.group(1).strip() if m else "Untitled Manuscript"


def build_title_page(journal_id: str, journal_name: str, title: str, stem: str) -> str:
    stem_tex = stem.replace("_", "\\_")
    if journal_id in ("caie", "eswa"):
        decl_extra = (
            "\\section*{CRediT authorship contribution statement}\n"
            f"\\textbf{{{AUTHOR_NAME}:}} Conceptualization, Methodology, Software, Formal analysis, "
            "Investigation, Validation, Writing -- original draft, Writing -- review \\& editing, Visualization.\n\n"
            "\\section*{Declaration of competing interest}\n"
            "The author declares no known competing financial interests or personal relationships.\n\n"
            "\\section*{Declaration of generative AI and AI-assisted technologies in the writing process}\n"
            "During manuscript preparation, AI-assisted editing tools were used strictly for LaTeX formatting "
            "and cross-table numerical verification. All theorems, algorithms, and experimental audits remain the author's responsibility.\n"
        )
    else:
        decl_extra = (
            "\\section*{Notes on contributors}\n"
            f"\\textbf{{{AUTHOR_NAME}}} is a graduate researcher in Industrial Systems Engineering at International University, "
            "Vietnam National University Ho Chi Minh City, focusing on livestock biosecurity routing, exact optimization, and formal verification.\n\n"
            "\\section*{Disclosure statement}\n"
            "No potential conflict of interest was reported by the author.\n\n"
            "\\section*{Funding}\n"
            "This research received no external grant funding.\n"
        )

    return f"""\\documentclass[12pt,a4paper]{{article}}
\\usepackage[margin=25mm]{{geometry}}
\\usepackage[T1]{{fontenc}}
\\usepackage{{xurl}}
\\usepackage{{hyperref}}
\\begin{{document}}

\\begin{{center}}
{{\\large\\bfseries Title Page -- Double-Blind Peer Review Submission}}\\\\[6pt]
{{\\normalsize Target Journal: \\emph{{{journal_name}}}}}\\\\[12pt]
{{\\Large\\bfseries {title}}}\\\\[14pt]
\\textbf{{{AUTHOR_NAME}}}\\textsuperscript{{a,b,*}}\\\\[4pt]
\\small
\\textsuperscript{{a}}{AUTHOR_AFFIL_1}\\\\
\\textsuperscript{{b}}{AUTHOR_AFFIL_2}\\\\[6pt]
*Corresponding author Email: \\texttt{{{AUTHOR_EMAIL}}}\\\\
ORCID: \\texttt{{{AUTHOR_ORCID}}}
\\end{{center}}

\\vspace{{1em}}
\\hrule
\\vspace{{1em}}

{decl_extra}
\\section*{{Data availability}}
All benchmark instances, independent verification scripts, Lean~4 formal proofs, and raw experiment logs are archived at \\texttt{{https://github.com/{REPO_ID}}} (anonymized package linked for \\texttt{{{stem_tex}\\_BlindSubmission.pdf}}).

\\end{{document}}
"""


def strip_common_identity(tex: str) -> str:
    tex = re.sub(
        r"\\section\*\{CRediT authorship contribution statement\}.*?(?=\\section\*\{|\\bibliographystyle|\\end\{multicols\}|\\end\{document\})",
        "",
        tex,
        flags=re.S,
    )
    tex = re.sub(
        r"\\section\*\{Notes on contributors\}.*?(?=\\section\*\{|\\bibliographystyle|\\end\{multicols\}|\\end\{document\})",
        "",
        tex,
        flags=re.S,
    )
    tex = re.sub(
        r"\\texttt\{vkas0812-sys/ba-vrp\}",
        "the anonymized supplementary artifact archive (available to reviewers upon request)",
        tex,
    )
    tex = re.sub(r"https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", "the anonymized supplementary archive", tex)
    tex = re.sub(r"vkas0812-sys", "anonymous-repository", tex)
    tex = re.sub(r"Vuong\s+Kha\s+Anh\s+Son|V\.?\s*K\.?\s*A\.?\s*Son", "Anonymous Author(s)", tex)
    tex = re.sub(r"[A-Za-z0-9._%+-]+@hcmiu\.edu\.vn", "anonymous@example.edu", tex)
    tex = re.sub(r"0000-0000-0000-0000", "0000-0000-0000-XXXX", tex)
    return tex


def blind_caie(tex: str) -> str:
    tex = re.sub(r"\\documentclass\[[^\]]*\]\{cas-dc\}", r"\\documentclass[review,12pt,authoryear]{elsarticle}", tex)
    if "\\usepackage{hyperref}" not in tex:
        tex = tex.replace("\\usepackage{xurl}", "\\usepackage{xurl}\n\\usepackage{hyperref}")
    shim = (
        "\\providecommand{\\shorttitle}[1]{}\n"
        "\\providecommand{\\sep}{; }\n"
        "\\journal{Computers \\& Industrial Engineering}\n\n"
        "\\newenvironment{caiegraphical}{\\clearpage\\section*{Graphical Abstract}\\begin{center}}{\\end{center}\\clearpage}\n"
        "\\newenvironment{caiehighlights}{\\clearpage\\section*{Highlights}\\begin{itemize}}{\\end{itemize}\\clearpage}\n"
    )
    # Wait: keep literal \begin{graphicalabstract} & \begin{highlights} so VER-GRAPH-ABS / VER-HL-RULES match!
    # Redefine graphicalabstract & highlights safely using \renewenvironment / \newenvironment with @ifundefined
    shim = (
        "\\providecommand{\\shorttitle}[1]{}\n"
        "\\providecommand{\\sep}{; }\n"
        "\\journal{Computers \\& Industrial Engineering}\n"
        "\\makeatletter\n"
        "\\@ifundefined{graphicalabstract}{\\newenvironment{graphicalabstract}{\\clearpage\\section*{Graphical Abstract}\\begin{center}}{\\end{center}\\clearpage}}{}\n"
        "\\@ifundefined{highlights}{\\newenvironment{highlights}{\\clearpage\\section*{Highlights}\\begin{itemize}}{\\end{itemize}\\clearpage}}{}\n"
        "\\makeatother\n\n"
    )
    tex = tex.replace("\\begin{document}", shim + "\\begin{document}")
    for macro in ("shortauthors", "author", "cormark", "ead", "affiliation", "cortext", "shorttitle"):
        tex = strip_macro_calls(tex, macro)
    # Normalize \title[mode=title]{...} -> \title{...} for elsarticle
    tex = re.sub(r"\\title\[[^\]]*\]", r"\\title", tex)
    # Remove cas-dc layout tweaks not needed in elsarticle
    tex = tex.replace("\\let\\WriteBookmarks\\relax\n", "")
    tex = tex.replace("\\def\\floatpagepagefraction{1}\n", "")
    tex = tex.replace("\\def\\textpagefraction{.001}\n", "")
    # Move \begin{graphicalabstract} & \begin{highlights} cleanly outside frontmatter (after \end{frontmatter}) if elsarticle conflicts, OR keep inside frontmatter if supported.
    # Let's wrap title+abstract+keyword in frontmatter, placing graphicalabstract and highlights right after \maketitle-less \end{frontmatter}.
    # Handle cas-dc plural keywords -> elsarticle singular keyword
    tex = tex.replace("\\begin{keywords}", "\\begin{keyword}").replace("\\end{keywords}", "\\end{keyword}")
    ga_m = re.search(r"\\begin\{graphicalabstract\}.*?\\end\{graphicalabstract\}", tex, flags=re.S)
    hl_m = re.search(r"\\begin\{highlights\}.*?\\end\{highlights\}", tex, flags=re.S)
    ga_blk = ga_m.group(0) if ga_m else ""
    hl_blk = hl_m.group(0) if hl_m else ""
    if ga_m:
        tex = tex.replace(ga_blk, "")
    if hl_m:
        tex = tex.replace(hl_blk, "")
    tex = re.sub(r"(\\begin\{document\}\s*)", r"\1\\begin{frontmatter}\n", tex, count=1)
    tex = re.sub(
        r"(\\end\{keyword\})",
        lambda m: f"{m.group(1)}\n\\end{{frontmatter}}\n\n{hl_blk}\n\n{ga_blk}\n",
        tex,
        count=1,
    )
    tex = tex.replace("\\maketitle", "")
    tex = shift_graphicspath(tex)
    tex = strip_common_identity(tex)
    return tex


def blind_eswa(tex: str) -> str:
    tex = re.sub(
        r"\\documentclass\[[^\]]*\]\{elsarticle\}",
        r"\\documentclass[review,12pt,authoryear]{elsarticle}",
        tex,
    )
    for macro in ("author", "ead", "cortext", "affiliation"):
        tex = strip_macro_calls(tex, macro)
    tex = shift_graphicspath(tex)
    tex = strip_common_identity(tex)
    return tex


def blind_jipe(tex: str) -> str:
    tex = re.sub(r"\\definecolor\{orcidgreen\}.*?\n", "", tex)
    tex = re.sub(r"\\newcommand\{\\orcidbadge\}.*?\n", "", tex)
    tex = re.sub(
        r"\{\\sffamily\\normalsize\\textbf\{Vuong Kha Anh Son\}.*?\\par\}\s*\n\s*\\vspace\{1\.5mm\}\s*\n\s*\{\\footnotesize\\itshape.*?\\par\}",
        r"{\\sffamily\\normalsize\\itshape Anonymous Manuscript (Double-Blind Peer Review)\\par}",
        tex,
        flags=re.S,
    )
    tex = shift_graphicspath(tex)
    tex = strip_common_identity(tex)
    return tex


def main() -> int:
    base_dir = pathlib.Path(__file__).resolve().parent
    sub_dir = base_dir / "submission"
    sub_dir.mkdir(exist_ok=True)

    specs = [
        ("01_CAIE_Elsevier_Sample", "caie", "Computers \\& Industrial Engineering", blind_caie),
        ("02_ESWA_Elsevier_Sample", "eswa", "Expert Systems with Applications", blind_eswa),
        ("03_JIPE_TaylorFrancis_Sample", "jipe", "Journal of Industrial and Production Engineering", blind_jipe),
    ]

    for stem, jid, jname, fn in specs:
        src = (base_dir / f"{stem}.tex").read_text(encoding="utf-8")
        title = extract_title(src, jid)
        blinded = fn(src)
        (sub_dir / f"{stem}_BlindSubmission.tex").write_text(blinded, encoding="utf-8")
        (sub_dir / f"{stem}_TitlePage.tex").write_text(
            build_title_page(jid, jname, title, stem),
            encoding="utf-8",
        )
        print(f"Generated: submission/{stem}_BlindSubmission.tex and submission/{stem}_TitlePage.tex")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
