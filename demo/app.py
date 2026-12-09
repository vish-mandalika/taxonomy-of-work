"""Taxonomy of Work demo app (Sprint 5).

  streamlit run demo/app.py          # from the repo root

Tabs:
  1. Explore the taxonomy  - sunburst of the 46 task leaves (L3 > L2 > leaf), filter by job family
  2. Find tasks            - type any work description, get the closest task leaves
  3. Initiatives           - an initiative -> its activities, tasks (with the job-posting lines
                             behind each) and skills ("Why this skill?");
                             typed text runs the full pipeline live on request (Sprint 6)
  4. How good is it?       - test scores per method (reports/sprint5_eval_summary.csv), LLM use

Links open a view directly: ?view=Initiatives&initiative=T17 (tab names as shown).
Theme (fonts, light/dark colours): .streamlit/config.toml.

Data: demo/data/taxonomy.json (python -m src.demo.export_taxonomy) and data/initiatives/.
Week 2 inputs, shown automatically once the files exist:
  demo/data/initiative_tasks.csv   initiative_id, task_id, score           (python -m src.initiatives.map_tasks)
  demo/data/initiative_activities.csv  the LLM's activities and their matched tasks
  demo/data/task_skill_map.csv     task_id, skill, score, evidence, semantic, cooccurrence,
                                   onet_prior                              (Vish: affinity table)
  Until it exists the skills view uses demo/data/task_skill_map_sample.csv, shown as sample data
  (python -m src.demo.sample_skill_map: meaning similarity only).
"""
import html
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))      # so the app can import the pipeline (src.initiatives.live)
from src.initiatives import map_tasks as mt  # noqa: E402
from src.initiatives.live import (OUTSIDE, PARTLY, LiveError, open_pipeline,  # noqa: E402
                                  read_initiatives, run_many, supporting_postings)
from src.config import load_config  # noqa: E402
from src.mapping.selection import select_skills  # noqa: E402
DATA = ROOT / "demo/data"
INIT_DIR = ROOT / "data/initiatives"
INITIATIVE_TASKS = DATA / "initiative_tasks.csv"
INITIATIVE_ACTIVITIES = DATA / "initiative_activities.csv"
TASK_SKILL_MAP = DATA / "task_skill_map.csv"
TASK_SKILL_SAMPLE = DATA / "task_skill_map_sample.csv"   # python -m src.demo.sample_skill_map
SECTION_B_MAP = DATA / "task_sectionb_map.csv"            # python -m src.section_b.map_skills
EVAL_SUMMARY = ROOT / "reports/sprint5_eval_summary.csv"
EVAL_BY_INIT = ROOT / "reports/sprint5_eval_by_initiative.csv"
TOKEN_LOG = ROOT / "reports/token_log.csv"
SIGNALS = {"semantic": "Meaning similarity", "cooccurrence": "Co-occurrence in postings",
           "onet_prior": "O*NET prior"}
# The affinity table's evidence text gives each signal's percentile, e.g.
# "semantic 0.25 (centred +0.03, pct 0.67); prior +0.52 IM via ... (pct 0.88); cooc n/a"
EVIDENCE_PCT = {"semantic": r"semantic [^;]*?pct ([0-9.]+)\)",
                "onet_prior": r"prior [^;]*\(pct ([0-9.]+)\)",
                "cooccurrence": r"cooc [^;]*?pct ([0-9.]+)\)"}
DEMO_PICKS = {"T17": "Main example", "T09": "Biggest gain", "T20": "Honest limit",
              "X01": "TA example: adopt AI"}
# Extra demo initiatives (not in the gold set), pre-computed by python -m src.demo.precompute_examples
EXTRA_INITIATIVES = DATA / "extra_initiatives.csv"
EXTRA_TASKS = DATA / "extra_tasks.csv"
EXTRA_ACTIVITIES = DATA / "extra_activities.csv"

# One hue per L3 area, fixed order (validated categorical palette, light surface).
L3_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]

st.set_page_config(page_title="Taxonomy of Work", page_icon=":material/account_tree:",
                   layout="wide")


# ---------- data ----------

@st.cache_data
def load_taxonomy():
    d = json.loads((DATA / "taxonomy.json").read_text(encoding="utf-8"))
    l3 = {n["id"]: n for n in d["l3"]}
    l2 = {n["id"]: n for n in d["l2"]}
    leaves = pd.DataFrame(d["leaves"])
    leaves["l2_name"] = leaves.l2.map(lambda x: l2[x]["name"])
    leaves["l3_name"] = leaves.l3.map(lambda x: l3[x]["name"])
    leaves["label"] = leaves.id + "  " + leaves.name
    centroids = np.array(leaves.centroid.tolist(), dtype=np.float32)
    colors = {l3[k]["name"]: L3_COLORS[i] for i, k in enumerate(sorted(l3))}
    return d, l3, l2, leaves, centroids, colors


@st.cache_data
def load_initiatives():
    inits = pd.read_csv(INIT_DIR / "initiatives.csv", dtype=str)
    if EXTRA_INITIATIVES.exists():
        extra = pd.read_csv(EXTRA_INITIATIVES, dtype=str).assign(split="demo (not scored)")
        inits = pd.concat([inits, extra], ignore_index=True)
    key_path = INIT_DIR / "author_key.csv"
    key = pd.read_csv(key_path, dtype=str).fillna("") if key_path.exists() else None
    return inits, key


@st.cache_data
def load_labels():
    """{labeler: DataFrame(initiative_id, tasks, skills, notes)} for every fully labeled sheet."""
    assign = INIT_DIR / "label_assignment.csv"
    if not assign.exists():
        return {}
    out = {}
    for name in pd.read_csv(assign, dtype=str).labeler.unique():
        path = INIT_DIR / "labeling" / f"{name}.xlsx"
        if path.exists():
            df = pd.read_excel(path, sheet_name="Label", dtype=str).fillna("")
            if (df.tasks.str.strip() != "").all():
                out[name] = df.set_index("initiative_id")
    return out


@st.cache_resource(show_spinner="Loading the embedding model…")
def load_model(name):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(name)


def rank_tasks(text, model_name, centroids):
    v = load_model(model_name).encode([text], normalize_embeddings=True)[0]
    return centroids @ v


def optional_csv(path, extra=None):
    """Read a pipeline output, plus the matching pre-computed extra-examples file if present."""
    if not path.exists():
        return None
    df = pd.read_csv(path, dtype={"task_id": str, "initiative_id": str})
    if extra is not None and extra.exists():
        df = pd.concat([df, pd.read_csv(extra, dtype={"task_id": str, "initiative_id": str})],
                       ignore_index=True)
    return df


@st.cache_data
def load_sources():
    """Statement text -> 'posting title, agency', to cite where each example comes from."""
    s = pd.read_csv(DATA / "statements.csv.gz", usecols=["text", "posting_title", "agency"])
    s = s.drop_duplicates("text")
    return dict(zip(s.text, s.posting_title + ", " + s.agency))


@st.cache_data
def load_skill_map():
    """The real affinity table if Vish's file exists, else the sample one. Returns (df, is_sample)."""
    for path, sample in ((TASK_SKILL_MAP, False), (TASK_SKILL_SAMPLE, True)):
        if path.exists():
            m = pd.read_csv(path, dtype={"task_id": str})
            m["task_id"] = m.task_id.str.zfill(3)
            m = m.rename(columns={"prior": "onet_prior", "cooc": "cooccurrence"})  # Vish's names
            ev = m.get("evidence", pd.Series("", index=m.index)).fillna("").astype(str)
            for col, pattern in EVIDENCE_PCT.items():
                if col not in m:   # fall back to the percentile written in the evidence text
                    m[col] = pd.to_numeric(ev.str.extract(pattern)[0], errors="coerce")
            return m, sample
    return None, False


d, L3, L2, leaves, centroids, COLORS = load_taxonomy()
inits, author_key = load_initiatives()


# ---------- look and feel ----------

def is_dark():
    return getattr(st.context, "theme", None) is not None and st.context.theme.type == "dark"


def inject_css():
    accent = "#8b84f8" if is_dark() else "#4f46e5"
    st.markdown(f"""<style>
.tw-eyebrow {{font-size:.74rem; font-weight:600; letter-spacing:.09em; text-transform:uppercase;
  color:{accent}; margin-bottom:-.6rem}}
.tw-lede {{font-size:1.06rem; line-height:1.55; opacity:.72; max-width:50rem; margin:-.2rem 0 .4rem}}
.tw-step {{display:flex; align-items:baseline; gap:.65rem; margin:1.6rem 0 .25rem}}
.tw-step .num {{display:inline-flex; align-items:center; justify-content:center; flex:none;
  width:1.55rem; height:1.55rem; border-radius:50%; font-size:.8rem; font-weight:600;
  background:{accent}1f; color:{accent}; transform:translateY(-.1rem)}}
.tw-step .title {{font-size:1.12rem; font-weight:650}}
.tw-step .sub {{font-size:.9rem; opacity:.6}}
.tw-quote {{border-left:3px solid {accent}; padding:.15rem 0 .15rem .9rem; margin:.2rem 0 .4rem;
  font-size:1.02rem; line-height:1.55}}
.tw-flow {{display:grid; grid-template-columns:minmax(0,1.05fr) 1.4rem minmax(0,1fr);
  gap:.45rem .5rem; align-items:stretch}}
.tw-act {{display:flex; gap:.6rem; padding:.5rem .75rem; border:1px solid rgba(128,128,128,.22);
  border-radius:.6rem; font-size:.93rem; line-height:1.4}}
.tw-act .n {{opacity:.45; font-variant-numeric:tabular-nums; min-width:1rem; font-weight:600}}
.tw-arrow {{display:flex; align-items:center; justify-content:center; opacity:.35}}
.tw-tasks {{display:flex; flex-wrap:wrap; gap:.35rem; align-items:center; align-content:center}}
.tw-chip {{display:inline-flex; align-items:center; gap:.42rem; padding:.22rem .65rem .22rem .5rem;
  border-radius:999px; font-size:.85rem; line-height:1.35; background:var(--bg);
  border:1px solid var(--bd)}}
.tw-chip .dot {{width:.55rem; height:.55rem; border-radius:50%; background:var(--c); flex:none}}
.tw-chip .id {{opacity:.55; font-variant-numeric:tabular-nums}}
.tw-none {{font-size:.85rem; opacity:.5; font-style:italic}}
.tw-legend {{display:flex; flex-wrap:wrap; gap:.4rem 1rem; font-size:.8rem; opacity:.75;
  margin:.1rem 0 .7rem}}
.tw-legend span {{display:inline-flex; align-items:center; gap:.35rem}}
.tw-legend i {{width:.55rem; height:.55rem; border-radius:50%; display:inline-block}}
.tw-foot {{font-size:.8rem; opacity:.5; margin-top:2.5rem}}
button[data-baseweb="tab"] p {{font-size:.98rem; font-weight:500}}
button[data-baseweb="tab"] {{padding-bottom:.55rem}}
.tw-how {{display:grid; grid-template-columns:repeat(4, minmax(0,1fr)); gap:.6rem; margin:.2rem 0 .9rem}}
.tw-how div {{position:relative; padding:.65rem .8rem; border-radius:.6rem;
  background:{accent}0f; border:1px solid {accent}26}}
.tw-how b {{display:block; font-size:.92rem}}
.tw-how span {{font-size:.8rem; opacity:.68; line-height:1.35; display:block; margin-top:.1rem}}
.tw-how div:not(:last-child)::after {{content:"→"; position:absolute; right:-.55rem; top:50%;
  transform:translateY(-50%); opacity:.4; font-size:.8rem}}
.tw-cards {{display:grid; grid-template-columns:repeat(auto-fill, minmax(255px, 1fr)); gap:.65rem;
  margin:.2rem 0 .4rem}}
.tw-card {{border:1px solid rgba(128,128,128,.22); border-left:4px solid var(--c);
  border-radius:.6rem; padding:.7rem .85rem .75rem; display:flex; flex-direction:column; gap:.2rem}}
.tw-card .top {{display:flex; justify-content:space-between; gap:.6rem; font-size:.76rem; opacity:.62}}
.tw-card .top span:first-child {{white-space:nowrap}}
.tw-card .top span:last-child {{white-space:nowrap; overflow:hidden; text-overflow:ellipsis}}
.tw-card .name {{font-weight:600; font-size:.97rem; line-height:1.3}}
.tw-card .grp {{font-size:.8rem; opacity:.62; line-height:1.3; margin-bottom:.55rem}}
.tw-card .bar {{height:5px; border-radius:3px; background:rgba(128,128,128,.18); margin-top:auto;
  overflow:hidden}}
.tw-card .bar i {{display:block; height:100%; border-radius:3px; background:var(--c)}}
.tw-card .meta {{display:flex; justify-content:space-between; font-size:.76rem; opacity:.62;
  font-variant-numeric:tabular-nums}}
.tw-ev {{display:flex; flex-direction:column; gap:.55rem; margin:.35rem 0 .2rem}}
.tw-ev div {{border-left:3px solid var(--c); padding:.1rem 0 .1rem .8rem}}
.tw-ev q {{display:block; font-size:.93rem; line-height:1.45;}}
.tw-ev span {{display:block; font-size:.78rem; opacity:.62; margin-top:.15rem}}
@media (max-width: 760px) {{
  .tw-flow {{grid-template-columns:1fr}} .tw-arrow {{display:none}}
  .tw-tasks {{padding:0 0 .5rem 1.6rem}}
  .tw-how {{grid-template-columns:1fr 1fr}} .tw-how div::after {{display:none}}
}}
</style>""", unsafe_allow_html=True)


def step(n, title, sub=""):
    st.markdown(f'<div class="tw-step"><span class="num">{n}</span><span class="title">'
                f'{html.escape(title)}</span><span class="sub">{html.escape(sub)}</span></div>',
                unsafe_allow_html=True)


def chip(task_id):
    """A task as a pill, coloured by its area (same colours as the sunburst)."""
    r = leaves.set_index("id").loc[task_id]
    c = COLORS[r.l3_name]
    return (f'<span class="tw-chip" style="--c:{c};--bg:{c}1a;--bd:{c}55" '
            f'title="{html.escape(r.l3_name)} › {html.escape(r.l2_name)}"><span class="dot"></span>'
            f'<span class="id">{task_id}</span>{html.escape(r["name"])}</span>')


def area_legend():
    st.markdown('<div class="tw-legend">' + "".join(
        f'<span><i style="background:{c}"></i>{html.escape(a)}</span>'
        for a, c in COLORS.items()) + "</div>", unsafe_allow_html=True)


def task_cards(task_ids, scores, activities=None, label="similarity"):
    """Tasks as cards: area stripe, name, group, a similarity bar, and which activities chose it."""
    info = leaves.set_index("id")
    acts = list(activities) if activities is not None else [None] * len(task_ids)
    cards = []
    for t, sc, a in zip(task_ids, scores, acts):
        r = info.loc[t]
        c = COLORS[r.l3_name]
        used = ""
        if isinstance(a, str) and a:
            nos = sorted({int(x) for x in a.split(";")})
            used = ("activity " if len(nos) == 1 else "activities ") + ", ".join(map(str, nos))
        cards.append(
            f'<div class="tw-card" style="--c:{c}"><div class="top"><span>task {t}</span>'
            f'<span>{html.escape(r.l3_name)}</span></div>'
            f'<div class="name">{html.escape(r["name"])}</div>'
            f'<div class="grp">{html.escape(r.l2_name)}</div>'
            f'<div class="bar"><i style="width:{max(0.0, min(1.0, float(sc))) * 100:.0f}%"></i></div>'
            f'<div class="meta"><span>{label} {float(sc):.2f}</span><span>{used}</span></div></div>')
    st.markdown(f'<div class="tw-cards">{"".join(cards)}</div>', unsafe_allow_html=True)


# ---------- shared pieces ----------

def leaf_counts(family):
    if family == "All job families":
        return leaves.statements
    return leaves.families.map(lambda f: f.get(family, 0))


def wrap(text, width=18):
    """Break a label onto short lines so the sunburst can show it at a readable size."""
    lines, cur = [], ""
    for w in text.split():
        if cur and len(cur) + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return "<br>".join(lines + [cur])


def tint(hex_color, amount):
    """Mix a color toward white (amount 0..1): areas full color, groups and tasks lighter."""
    rgb = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(c + (255 - c) * amount):02x}" for c in rgb)


def sunburst(family):
    df = leaves.assign(n=leaf_counts(family))
    df = df[df.n > 0]
    ids, labels, parents, values, colors, hover = [], [], [], [], [], []
    for l3_id, g3 in df.groupby("l3"):
        base = COLORS[L3[l3_id]["name"]]
        ids.append(l3_id); parents.append(""); labels.append(wrap(L3[l3_id]["name"], 16))
        values.append(int(g3.n.sum())); colors.append(base); hover.append(L3[l3_id]["name"])
        for l2_id, g2 in g3.groupby("l2"):
            ids.append(l2_id); parents.append(l3_id); labels.append(wrap(L2[l2_id]["name"]))
            values.append(int(g2.n.sum())); colors.append(tint(base, 0.35))
            hover.append(L2[l2_id]["name"])
            for r in g2.itertuples():
                ids.append(r.id); parents.append(l2_id); labels.append(wrap(r.name, 24))
                values.append(int(r.n)); colors.append(tint(base, 0.6))
                hover.append(f"{r.name} (task {r.id})")
    dark = getattr(st.context, "theme", None) is not None and st.context.theme.type == "dark"
    fig = go.Figure(go.Sunburst(
        ids=ids, labels=labels, parents=parents, values=values, branchvalues="total",
        customdata=hover, maxdepth=2, insidetextorientation="horizontal",
        marker=dict(colors=colors, line=dict(width=2, color="#0e1117" if dark else "#ffffff")),
        textfont=dict(size=13, color="#1a1a19"),
        hovertemplate="<b>%{customdata}</b><br>%{value} task statements"
                      "<br>%{percentRoot:.1%} of shown<extra></extra>"))
    fig.update_layout(margin=dict(t=8, l=8, r=8, b=8), height=660,
                      uniformtext=dict(minsize=10, mode="hide"))
    return fig


def leaf_card(leaf):
    st.markdown(chip(leaf["id"]), unsafe_allow_html=True)
    st.markdown(f"#### {leaf['name']}")
    st.caption(f"{leaf['l3_name']}  ›  {leaf['l2_name']}"
               + ("  ·  provisional (not stable across seeds)" if leaf["provisional"] else ""))
    st.write(leaf["description"])
    with st.container(horizontal=True):
        st.metric("Task statements", leaf["statements"], border=True)
        st.metric("Postings", leaf["postings"], border=True)
        st.metric("Agencies", leaf["agencies"], border=True)

    fam = pd.Series(leaf["families"]).sort_values()
    fig = px.bar(fam, orientation="h", labels={"index": "", "value": "statements"})
    fig.update_traces(marker_color=COLORS[leaf["l3_name"]], width=0.6,
                      hovertemplate="%{y}: %{x} statements<extra></extra>")
    fig.update_layout(height=40 + 26 * len(fam), margin=dict(t=4, l=4, r=4, b=4),
                      showlegend=False, xaxis_title=None, yaxis_title=None)
    st.markdown("**Where it shows up (job families)**")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    st.markdown("**Example statements from postings**")
    sources = load_sources()
    for ex in leaf["examples"][:5]:
        src = sources.get(ex)
        st.markdown(f"- {ex}" + (f"  \n  <span style='opacity:.65'>— {src}</span>" if src else ""),
                    unsafe_allow_html=True)

    sb = load_section_b()
    if sb is not None:
        mine = sb[sb.task_id == leaf["id"]].sort_values("rank").head(5)
        if len(mine):
            st.markdown("**Section B skills for this task**")
            st.markdown("  \n".join(f"{r.sb_name} <span style='opacity:.65'>· {r.sb_l2} · "
                                     f"{r.semantic:.2f}</span>" for r in mine.itertuples()),
                        unsafe_allow_html=True)

    o = leaf["onet"]
    with st.expander("How it compares with O*NET"):
        st.markdown(f"- Closest O*NET task: *{o['nearest_task']}* (cosine {o['nearest_sim']:.2f})\n"
                    f"- Most common O*NET work activity: **{o['top_gwa']}** "
                    f"({o['purity']:.0%} of statements)")


def task_table(scores, top=8):
    df = leaves.assign(similarity=scores).sort_values("similarity", ascending=False).head(top)
    return df[["id", "name", "l2_name", "l3_name", "similarity"]].rename(columns={
        "id": "Task", "name": "Name", "l2_name": "Group", "l3_name": "Area",
        "similarity": "Similarity"})


SIM_COL = st.column_config.ProgressColumn("Similarity", min_value=0.0, max_value=1.0,
                                          format="%.2f")


@st.cache_data
def load_section_b():
    if not SECTION_B_MAP.exists():
        return None
    return pd.read_csv(SECTION_B_MAP, dtype={"task_id": str})


def section_b_view(task_ids):   # how many topics: mapping.sectionb.selection in config.yaml
    """Section B's skill topics for a set of tasks: dense table (src.mapping.sectionb), chosen by select_skills."""
    sb = load_section_b()
    if sb is None:
        return
    hit = sb[sb.task_id.isin(task_ids)]
    if hit.empty:
        return
    sel = select_skills(task_ids, hit, selection=load_config()["mapping"]["sectionb"]["selection"],
                        skill_col="sb_name", score_col="score")
    agg = (hit.groupby(["sb_name", "sb_l2"])
           .agg(score=("score", "sum"), tasks=("rank", lambda r: int((r <= 5).sum())),
                similarity=("semantic", "max"), status=("sb_status", "first"))
           .reset_index().set_index("sb_name").loc[sel.sb_name].reset_index())
    st.markdown("**Section B's skill taxonomy**")
    st.caption(f"Section B's {sb.sb_topic.nunique()} skill topics (their mixed_unresolved topics left out), "
               "matched to each task by meaning similarity. From tasks = tasks with the topic in their top 5. "
               "Co-occurrence is added once Section B shares which postings each topic comes from.")
    st.dataframe(agg.rename(columns={"sb_name": "Section B skill", "sb_l2": "Their group",
                                     "tasks": "From tasks", "similarity": "Similarity",
                                     "status": "Their status"})
                 [["Section B skill", "Their group", "From tasks", "Similarity", "Their status"]],
                 hide_index=True, width="stretch", column_config={"Similarity": SIM_COL})
    info = leaves.set_index("id")
    with st.expander("Why these Section B skills?"):
        for name in agg.sb_name:
            for r in hit[hit.sb_name == name].sort_values("semantic", ascending=False).head(1).itertuples():
                st.markdown(f"**{name}** ← {r.task_id} {info.loc[r.task_id, 'name']} "
                            f"<span style='opacity:.65'>(similarity {r.semantic:.2f})</span>  \n"
                            f"<span style='opacity:.75'>{r.evidence}</span>",
                            unsafe_allow_html=True)


def skills_view(task_ids):   # how many skills: mapping.selection in config.yaml
    """Skills for a set of tasks: summed affinity, the three signals, and the evidence behind each."""
    m, sample = load_skill_map()
    if m is None:
        st.caption("Skills appear here once the task–skill mapping table "
                   "(demo/data/task_skill_map.csv) is in place.")
        return
    if sample:
        st.warning("**Sample data.** These skills come from a placeholder table (meaning "
                   "similarity only). The real affinity scores from the mapping table "
                   "(co-occurrence and O*NET prior included) replace it automatically.",
                   icon=":material/science:")
    hit = m[m.task_id.isin(task_ids)]
    if hit.empty:
        st.caption("No skills mapped to these tasks.")
        return
    sel = select_skills(task_ids, hit, load_config())
    agg = (hit.groupby("skill")
           .agg(score=("score", "sum"), tasks=("task_id", "nunique"),
                **{c: (c, "mean") for c in SIGNALS})
           .loc[sel.skill])
    shown = [c for c in SIGNALS if agg[c].notna().any()]
    table = agg.reset_index()[["skill", "score", "tasks"] + shown].rename(
        columns={"skill": "Skill", "score": "Affinity", "tasks": "From tasks", **SIGNALS})
    cfg = {"Affinity": st.column_config.NumberColumn(format="%.2f",
                                                     help="Summed over this initiative's tasks"),
           **{SIGNALS[c]: st.column_config.ProgressColumn(SIGNALS[c], min_value=0.0,
                                                          max_value=1.0, format="%.2f")
              for c in shown}}
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.plotly_chart(skills_chart(agg, shown), width="stretch",
                        config={"displayModeBar": False}, key=f"skills_{'_'.join(task_ids)}")
        missing = [SIGNALS[c] for c in SIGNALS if c not in shown]
        st.caption(f"Affinity summed over the {len(set(task_ids))} tasks. Each task's affinity "
                   "mixes " + " and ".join(signal_name(c) for c in shown) + "."
                   + (" Not in this table yet: " + ", ".join(missing).lower() + "."
                      if missing else ""))
        with st.expander("Table view: skills and signals", icon=":material/table:"):
            st.dataframe(table, hide_index=True, width="stretch", column_config=cfg)
    with right.container(border=True):
        st.markdown("**Why this skill?**")
        skill = st.segmented_control("Skill", list(agg.index), default=agg.index[0],
                                     key=f"why_{'_'.join(task_ids)}",
                                     label_visibility="collapsed")
        for r in hit[hit.skill == (skill or agg.index[0])].sort_values(
                "score", ascending=False).itertuples():
            sig = " · ".join(f"{signal_name(c)} {getattr(r, c):.2f}"
                             for c in SIGNALS if pd.notna(getattr(r, c)))
            st.markdown(chip(r.task_id), unsafe_allow_html=True)
            st.caption(sig + (f"  \n{r.evidence}" if isinstance(r.evidence, str)
                              and r.evidence and "pct" not in r.evidence else ""))


def signal_name(c):
    """Signal label for running text: 'meaning similarity', but 'O*NET prior' keeps its case."""
    name = SIGNALS[c]
    return name if name.startswith("O*NET") else name[0].lower() + name[1:]


def skills_chart(agg, shown):
    """Top skills as thin horizontal bars (one series, accent colour), best on top."""
    a = agg.iloc[::-1]
    accent = "#8b84f8" if is_dark() else "#4f46e5"
    ink = "#ececef" if is_dark() else "#1b1b19"
    hover = ["<br>".join(f"{SIGNALS[c]}: {getattr(r, c):.2f}" for c in shown
                         if pd.notna(getattr(r, c))) for r in a.itertuples()]
    fig = go.Figure(go.Bar(
        x=a.score, y=a.index, orientation="h", width=0.34,
        marker=dict(color=accent, cornerradius=4),
        text=[f"{v:.2f}" for v in a.score], textposition="outside", cliponaxis=False,
        textfont=dict(color=ink, size=12),
        customdata=np.c_[a.tasks, hover],
        hovertemplate="<b>%{y}</b><br>affinity %{x:.2f} from %{customdata[0]} tasks"
                      "<br>%{customdata[1]}<extra></extra>"))
    fig.update_layout(height=30 + 36 * len(a), margin=dict(t=4, l=4, r=44, b=4),
                      xaxis=dict(visible=False, range=[0, float(a.score.max()) * 1.12]),
                      yaxis=dict(tickfont=dict(size=13, color=ink)), showlegend=False,
                      plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    return fig


def SKILL_SCORES():
    """(pipeline skill F1, human agreement skill F1) on test, or None."""
    if not EVAL_SUMMARY.exists():
        return None
    s = pd.read_csv(EVAL_SUMMARY)
    s = s[(s.level == "skills") & (s.split == "test")]
    pipe, hum = s[~s.method.str.startswith("human")], s[s.method.str.startswith("human")]
    if pipe.empty or hum.empty:
        return None
    return float(pipe.micro_f1.iloc[0]), float(hum.micro_f1.iloc[0])


def load_scores():
    if not EVAL_SUMMARY.exists():
        return None
    s = pd.read_csv(EVAL_SUMMARY)
    return s[s.level == "tasks"]


def score_chart(test):
    """Test F1 per method; the method chosen on dev is highlighted, the rest muted."""
    human = test[test.method.str.startswith("human")]
    t = test[~test.method.str.startswith("human")].sort_values("micro_f1")
    chosen = t.method.str.contains("chosen on dev")
    names = t.method.str.replace(" (chosen on dev)", "", regex=False) \
        .str.replace("decompose + ", "Split into activities, ", regex=False) \
        .str.replace("llm_pick", "AI picks the task", regex=False) \
        .str.replace("centroid", "nearest task centre", regex=False) \
        .str.replace("statements", "nearest statements", regex=False) \
        .str.replace(r"baseline \(top-(\d)\)", r"Whole text, top \1 (baseline)", regex=True)
    fig = go.Figure(go.Bar(
        x=t.micro_f1, y=names, orientation="h", width=0.55,
        marker=dict(color=np.where(chosen, "#8b84f8" if is_dark() else "#4f46e5",
                                   "#5c5c63" if is_dark() else "#b9b9b3"), cornerradius=4),
        text=[f"{v:.2f}" for v in t.micro_f1], textposition="outside", cliponaxis=False,
        customdata=np.c_[t.micro_precision, t.micro_recall],
        hovertemplate="<b>%{y}</b><br>F1 %{x:.2f} · precision %{customdata[0]:.2f}"
                      " · recall %{customdata[1]:.2f}<extra></extra>"))
    fig.update_layout(height=60 + 52 * len(t), margin=dict(t=8, l=8, r=40, b=8),
                      xaxis=dict(range=[0, 1], title="F1 on the 20 test initiatives",
                                 gridcolor="rgba(128,128,128,.2)"),
                      yaxis_title=None, showlegend=False)
    if len(human):
        h = float(human.micro_f1.iloc[0])
        fig.add_vline(x=h, line=dict(color="#6b6b66", width=2, dash="dash"),
                      annotation_text=f"two people agree: {h:.2f}",
                      annotation_position="top", annotation_font=dict(size=12))
        fig.update_layout(margin=dict(t=36, l=8, r=40, b=8))
    return fig


# ---------- page ----------

inject_css()
st.markdown('<div class="tw-eyebrow">Capstone · Section A · Team 2</div>', unsafe_allow_html=True)
st.title("Taxonomy of Work")
st.markdown('<p class="tw-lede">What work does a business goal need, and which skills does that '
            'work take? A task taxonomy learned from federal job postings (USAJobs), and a '
            'pipeline that maps any initiative onto it.</p>', unsafe_allow_html=True)
_scores = load_scores()
with st.container(horizontal=True):
    st.metric("Task statements", f"{d['totals']['statements']:,}", border=True,
              delta="duty sentences", delta_color="off", delta_arrow="off",
              help=f"Duty sentences extracted from {d['totals']['postings']:,} postings")
    st.metric("Postings", f"{d['totals']['postings']:,}", border=True,
              delta="USAJobs · 11 job families", delta_color="off", delta_arrow="off",
              help="Federal job postings behind the final tasks")
    st.metric("Taxonomy", f"{len(leaves)} tasks", border=True,
              delta=f"{len(L2)} groups · {len(L3)} areas", delta_color="off", delta_arrow="off")
    if _scores is not None:
        _t = _scores[_scores.split == "test"]
        _best = _t[_t.method.str.contains("chosen on dev")]
        _base = _t[_t.method.str.startswith("baseline")]
        if len(_best) and len(_base):
            st.metric("Initiative → tasks, test F1", f"{_best.micro_f1.iloc[0]:.2f}", border=True,
                      delta=f"{_best.micro_f1.iloc[0] - _base.micro_f1.iloc[0]:+.2f} vs baseline",
                      help="20 held-out initiatives, mean over two independent labelers")

# ---------- live pipeline (Sprint 6) ----------

@st.cache_resource(show_spinner="Loading the pipeline…")
def live_pipeline():
    """The same pipeline as python -m src.run. Without an API key it is cache-only: text in the
    committed cache (gold set, examples) still maps, new text gets a LiveError asking for the key."""
    os.chdir(ROOT)                 # the pipeline reads repo-relative paths
    return open_pipeline()


NO_KEY = ("No API key, so only cached text can be mapped: the 30 gold-set initiatives and the "
          "demo examples. Add the key to `.env` to map new text. If you add a key, restart the app.")


def live_status(res):
    cost = "n/a" if res.cost_usd is None else f"${res.cost_usd:.3f}"
    n = res.activities.activity_no.nunique()
    if res.status == OUTSIDE:
        badge = ("Outside our taxonomy", "red", ":material/block:",
                 "Few or none of the activities match a task learned from federal postings, "
                 "so no tasks are claimed.")
    elif res.status == PARTLY:
        badge = ("Partly outside our taxonomy", "orange", ":material/rule:",
                 f"{len(res.unmatched)} of {n} activities have no good match.")
    else:
        badge = ("In our taxonomy", "green", ":material/check_circle:",
                 f"All {n} activities matched a task.")
    with st.container(horizontal=True, vertical_alignment="center"):
        st.badge(badge[0], color=badge[1], icon=badge[2])
        st.badge("Full pipeline · live", color="violet", icon=":material/auto_awesome:")
        st.caption(f"{badge[3]}  ·  {res.api_calls} LLM calls ({res.cache_hits} cached) · "
                   f"{res.input_tokens + res.output_tokens:,} tokens · {cost} · "
                   f"{res.seconds:.0f}s")


def activities_view(acts, hits):
    """acts: activity rows (activity_no, activity); hits: {activity_no: [task_id, ...]}."""
    step(1, "Activities", "Claude splits the goal into concrete work, then picks the task each "
                          "one matches")
    area_legend()
    cells = []
    for no, g in acts.groupby("activity_no"):
        tasks = "".join(chip(t) for t in hits.get(int(no), [])) \
            or '<span class="tw-none">no good match in the taxonomy</span>'
        cells.append(f'<div class="tw-act"><span class="n">{no}</span>'
                     f'<span>{html.escape(g.activity.iloc[0])}</span></div>'
                     f'<div class="tw-arrow">→</div><div class="tw-tasks">{tasks}</div>')
    st.markdown(f'<div class="tw-flow">{"".join(cells)}</div>', unsafe_allow_html=True)


def tasks_view(task_ids, scores, activities=None):
    task_ids = list(task_ids)
    step(2, "Tasks", f"{len(task_ids)} of the 46 learned tasks; bar = best match with an activity")
    if not task_ids:
        st.caption("No tasks: nothing in the taxonomy fits this initiative well enough.")
        return []
    task_cards(task_ids, list(scores), activities)
    return task_ids


@st.cache_resource(show_spinner=False)
def statement_vectors():
    meta = pd.read_csv(ROOT / mt.STATEMENTS, dtype={"leaf": str})
    return meta, np.load(ROOT / mt.STATEMENT_EMB).astype(np.float32)


@st.cache_data(show_spinner=False)
def find_postings(queries, k=3):
    """queries: ((task_id, (text, ...)), ...), hashable for the cache."""
    return supporting_postings(statement_vectors(), d["embedding_model"],
                               {t: list(qs) for t, qs in queries}, k)


def activity_queries(task_ids, task_activities, acts):
    """(task_id, (activity text, ...)) for the activities that chose each task."""
    text = {int(n): a for n, a in zip(acts.activity_no, acts.activity)}
    return tuple((t, tuple(text[int(n)] for n in str(nos).split(";") if n and int(n) in text))
                 for t, nos in zip(task_ids, task_activities))


def postings_view(posts, task_ids, key, why="the activities that chose it"):
    """Supporting postings: the real posting lines behind each task, one task at a time."""
    task_ids = [t for t in task_ids if t in set(posts.task_id)] if len(posts) else []
    if not task_ids:
        return
    info = leaves.set_index("id")
    with st.container(border=True):
        st.markdown("**Supporting postings**")
        st.caption(f"Lines from real job postings in each task, closest to {why}.")
        t = st.segmented_control(
            "Task", task_ids, default=task_ids[0], key=f"ev_{key}", label_visibility="collapsed",
            format_func=lambda x: f"{x} · {info.loc[x, 'name'][:34]}"
                                  + ("…" if len(info.loc[x, "name"]) > 34 else ""))
        t = t or task_ids[0]
        r = info.loc[t]
        items = "".join(
            f'<div><q>{html.escape(p.text)}</q><span>{html.escape(p.posting_title)} · '
            f'{html.escape(p.agency)} · match {p.similarity:.2f}</span></div>'
            for p in posts[posts.task_id == t].sort_values("rank").itertuples())
        st.markdown(f'<div class="tw-ev" style="--c:{COLORS[r.l3_name]}">{items}</div>',
                    unsafe_allow_html=True)
        st.caption(f"Task {t} is built from {r.statements} statements in {r.postings} postings "
                   f"from {r.agencies} agenc{'y' if r.agencies == 1 else 'ies'}.")


def batch_view():
    """Upload a CSV of initiatives, run them all through the live pipeline, download results."""
    st.subheader("Many initiatives at once", anchor=False)
    st.caption("Upload a CSV with a `description` column (and optionally `initiative_id`). Each "
               "row goes through the full pipeline; new text costs about 2 LLM calls (≈ $0.02), "
               "text seen before is free (cached).")
    up = st.file_uploader("Initiatives CSV", type="csv", label_visibility="collapsed")
    if up is None:
        return
    try:
        df = pd.read_csv(up, dtype=str)
        pipe = live_pipeline()
        items = read_initiatives(df, max_rows=pipe.live.get("max_batch", 50))
    except LiveError as e:
        st.error(str(e), icon=":material/error:")
        return
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as e:
        st.error(f"Could not read the CSV: {e}", icon=":material/error:")
        return
    if pipe.cache_only:
        st.info(NO_KEY, icon=":material/key_off:")
    key = (up.name, up.size, tuple(items))
    st.write(f"{len(items)} initiatives in **{up.name}**")
    done = st.session_state.get("batch")
    if not done or done[0] != key:
        if not st.button(f"Map all {len(items)} with the full pipeline", type="primary",
                         icon=":material/playlist_play:"):
            return
        bar = st.progress(0.0, text="Starting…")

        def tick(n, iid, r, err):
            bar.progress((n + 1) / len(items), text=f"{n + 1}/{len(items)}: {iid}"
                         + (" (failed)" if err else ""))

        res = run_many(live_pipeline(), items, on_result=tick)
        bar.empty()
        st.session_state["batch"] = done = (key, res)
    res = done[1]
    s = res["summary"]
    ok = s[s.status != "error"]
    cost = pd.to_numeric(ok.get("cost_usd"), errors="coerce").sum() if len(ok) else 0.0
    calls = int(ok.api_calls.sum()) if len(ok) else 0
    with st.container(horizontal=True):
        st.metric("Mapped", f"{len(ok)}/{len(s)}", border=True)
        st.metric("New LLM calls", calls, border=True)
        st.metric("Cost", f"${cost:.3f}", border=True)
    if len(ok) < len(s):
        st.error("Failed: " + "; ".join(f"{r.initiative_id}: {r.error}"
                                        for r in s[s.status == "error"].itertuples()),
                 icon=":material/error:")
    cols = [c for c in ["initiative_id", "status", "task_names", "top_skills",
                        "unmatched_activities", "cost_usd"] if c in s]
    icon = {"in taxonomy": "🟢 in taxonomy", "partly outside taxonomy": "🟠 partly outside",
            "outside taxonomy": "🔴 outside", "error": "⚠️ error"}
    view = s[cols].assign(status=s.status.map(lambda v: icon.get(v, v)))
    st.dataframe(view.rename(columns={
        "initiative_id": "Initiative", "status": "Status", "task_names": "Tasks",
        "top_skills": "Top skills", "unmatched_activities": "Unmatched",
        "cost_usd": "Cost ($)"}), hide_index=True, width="stretch", row_height=56,
        column_config={"Initiative": st.column_config.TextColumn(width=80),
                       "Status": st.column_config.TextColumn(width=140),
                       "Tasks": st.column_config.TextColumn(width="large"),
                       "Top skills": st.column_config.TextColumn(width="large"),
                       "Unmatched": st.column_config.NumberColumn(width=90),
                       "Cost ($)": st.column_config.NumberColumn(format="%.3f", width=80)})
    stem = Path(up.name).stem
    for col, part in zip(st.columns(5), ("summary", "tasks", "skills", "postings",
                                         "activities")):
        col.download_button(f"{part.capitalize()} CSV", res[part].to_csv(index=False),
                            file_name=f"{stem}_{part}.csv", mime="text/csv", width="stretch",
                            icon=":material/download:")


tab_explore, tab_search, tab_init, tab_score = st.tabs(
    ["Explore the taxonomy", "Find tasks", "Initiatives", "How good is it?"],
    key="view", bind="query-params")      # shareable links: ?view=Initiatives&initiative=T17

with tab_explore:
    family = st.selectbox("Job family", ["All job families"] + d["job_families"])
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.plotly_chart(sunburst(family), width="stretch")
        st.caption("Inner ring: 5 areas. Outer ring: 12 groups. Click a group to see its "
                   "tasks; click the centre to go back. Size = number of task statements.")
    with right.container(border=True):
        shown = leaves[leaf_counts(family) > 0].sort_values(["l3", "l2", "id"])
        pick = st.selectbox("Task details", shown.label, index=None,
                            placeholder="Choose a task…")
        if pick is None:
            biggest = shown.assign(n=leaf_counts(family)).sort_values("n").iloc[-1]
            pick = biggest.label
        leaf_card(leaves[leaves.label == pick].iloc[0])
    with st.expander("Table view: all tasks"):
        st.dataframe(leaves.assign(shown=leaf_counts(family))[
            ["id", "name", "l2_name", "l3_name", "shown", "postings", "provisional"]].rename(
            columns={"shown": "statements"}), hide_index=True, width="stretch")

with tab_search:
    st.markdown("Describe any piece of work in plain words. The app compares it with every "
                "task in the taxonomy (sentence embeddings, the same model used to build it).")
    query = st.text_input("Work description", icon=":material/search:",
                          placeholder="e.g. reconcile the general ledger before the audit")
    if query.strip():
        table = task_table(rank_tasks(query, d["embedding_model"], centroids), top=9)
        st.caption("Closest tasks, best first")
        task_cards(table.Task, table.Similarity)
        with st.expander("Table view"):
            st.dataframe(table, hide_index=True, width="stretch",
                         column_config={"Similarity": SIM_COL})

with tab_init:
    by_id = dict(zip(inits.initiative_id, inits.initiative_id + "  " + inits.title))
    picks = [i for i in DEMO_PICKS if i in by_id]
    # shareable link ?initiative=T17 (synced by hand: a bound selectbox would put the whole
    # displayed label in the URL)
    if "initiative" not in st.session_state and st.query_params.get("initiative") in by_id:
        st.session_state["initiative"] = st.query_params["initiative"]
    st.markdown('<div class="tw-how">'
                '<div><b>Initiative</b><span>a business goal, in plain words</span></div>'
                '<div><b>Activities</b><span>Claude splits it into 4–8 pieces of concrete '
                'work</span></div>'
                '<div><b>Tasks</b><span>each activity matched to the 46 tasks learned from '
                'postings</span></div>'
                '<div><b>Skills</b><span>O*NET skills (and Section B\'s) those tasks take, with '
                'evidence</span></div></div>', unsafe_allow_html=True)
    with st.container(border=True):
        if picks:
            with st.container(horizontal=True, gap="small"):
                for i in picks:
                    if st.button(f"{i} · {DEMO_PICKS[i]}", help=by_id[i],
                                 icon=":material/bookmark:"):
                        st.session_state["initiative"] = i
        left, right = st.columns(2, gap="medium")
        choice = left.selectbox("Gold-set initiative", list(by_id), index=None,
                                format_func=by_id.get, placeholder="Choose one of the 30 (or the TA example)…",
                                key="initiative")
        custom = right.text_area("…or describe your own", height=68,
                                 placeholder="e.g. Modernise how the agency handles benefit claims")
    if choice:
        st.query_params["initiative"] = choice
    else:
        st.query_params.pop("initiative", None)
    if choice:
        row = inits.set_index("initiative_id").loc[choice]
        text, iid = row.description, choice
        with st.container(horizontal=True, vertical_alignment="center"):
            st.badge(row.split.capitalize() if row.split in ("dev", "test") else "Demo example",
                     color="gray", icon=":material/label:")
            st.badge("Full pipeline · pre-computed", color="violet",
                     icon=":material/auto_awesome:")
        st.markdown(f'<div class="tw-quote"><b>{html.escape(row.title)}</b><br>'
                    f'{html.escape(text)}</div>', unsafe_allow_html=True)
    elif custom.strip():
        text, iid = custom, None
    else:
        text = iid = None
        st.caption("Pick an example above, or type a goal to map it live.")

    if text:
        info = leaves.set_index("id")
        pipeline = optional_csv(INITIATIVE_TASKS, EXTRA_TASKS)
        live_res = st.session_state.get("live", {}).get(text.strip()) if iid is None else None
        if pipeline is not None and iid in set(pipeline.initiative_id):
            got = pipeline[pipeline.initiative_id == iid].sort_values("score", ascending=False)
            acts = optional_csv(INITIATIVE_ACTIVITIES, EXTRA_ACTIVITIES)
            a = None
            if acts is not None:
                a = acts[acts.initiative_id == iid]
                hits = (a[a.picked] if "picked" in a else a[a["rank"] == 1])
                activities_view(a, {no: list(g.task_id) for no, g in hits.groupby("activity_no")})
            task_ids = tasks_view(got.task_id, got.score, got.get("activities"))
            if a is not None and len(a) and "activities" in got:
                q = activity_queries(got.task_id, got.activities, a)
            else:
                q = tuple((t, (text,)) for t in task_ids)
            postings_view(find_postings(q), task_ids, iid)
        elif live_res is not None:
            live_status(live_res)
            activities_view(live_res.activities,
                            {int(n): [t for t, nos in zip(live_res.tasks.task_id,
                                                          live_res.tasks.activities)
                                      if str(n) in nos.split(";")]
                             for n in live_res.activities.activity_no.unique()})
            task_ids = tasks_view(live_res.tasks.task_id, live_res.tasks.score,
                                  live_res.tasks.activities)
            postings_view(live_res.postings, task_ids, f"live_{live_res.run_id}")
        else:
            with st.container(horizontal=True, vertical_alignment="center"):
                st.badge("Baseline preview", color="gray", icon=":material/bolt:")
                st.caption("Instant, no LLM: the whole text compared with each task.")
            go_live = st.button("Map it with the full pipeline (Claude)", type="primary",
                                icon=":material/auto_awesome:",
                                help="Splits the text into activities with the LLM and matches "
                                     "each one, as for the gold-set initiatives. About 2 LLM "
                                     "calls; answers are cached, so the same text is free.")
            if go_live:
                try:
                    with st.spinner("Asking the LLM for activities and matching them…"):
                        res = live_pipeline().run(text)
                    st.session_state.setdefault("live", {})[text.strip()] = res
                    st.rerun()
                except LiveError as e:
                    st.error(f"The full pipeline could not run: {e}", icon=":material/error:")
            step(2, "Tasks", "baseline: closest tasks to the whole text (test F1 0.46; the "
                             "full pipeline scores 0.67)")
            table = task_table(rank_tasks(text, d["embedding_model"], centroids), top=6)
            task_cards(table.Task, table.Similarity)
            task_ids = list(table.Task)
            postings_view(find_postings(tuple((t, (text,)) for t in task_ids)), task_ids,
                          "baseline", why="the whole text")

        step(3, "Skills", "affinity of each skill to the chosen tasks, with the evidence")
        skills_view(task_ids)
        section_b_view(task_ids)

        # The labelers' answers and the per-initiative score; shown once labeling is finished.
        labels = load_labels()
        if iid and len(labels) >= 2 and all(iid in df.index for df in labels.values()):
            info = leaves.set_index("id")
            step(4, "Check", "what the two independent labelers chose for this initiative")
            with st.container(border=True):
                for name, df in labels.items():
                    r = df.loc[iid]
                    tasks = [t.strip().zfill(3) for t in r.tasks.replace(",", ";").split(";")
                             if t.strip()]
                    st.markdown(f"**{name.replace('_', ' ')}**&nbsp;&nbsp;" + " ".join(
                        chip(t) if t in info.index else html.escape(t) for t in tasks)
                        + f"<br><span style='opacity:.65;font-size:.88rem'>Skills: "
                          f"{html.escape(r.skills.replace(';', ', '))}</span>",
                        unsafe_allow_html=True)
                    if r.notes:
                        st.caption(f"{name.replace('_', ' ')}'s note: {r.notes}")
                if EVAL_BY_INIT.exists():
                    b = pd.read_csv(EVAL_BY_INIT)
                    b = b[(b.initiative_id == iid) & (b.level == "tasks")]
                    pipe = b[b.method.str.contains("chosen on dev")]
                    base = b[b.method.str.startswith("baseline")]
                    hum = b[b.method.str.startswith("human")]
                    if len(pipe) and len(base):
                        p, q = pipe.iloc[0], base.iloc[0]
                        with st.container(horizontal=True):
                            st.metric("Pipeline F1 (mean over labelers)", f"{p.f1:.2f}",
                                      f"{p.f1 - q.f1:+.2f} vs baseline", border=True)
                            st.metric("Baseline F1", f"{q.f1:.2f}", "whole-text match",
                                      delta_color="off", delta_arrow="off", border=True)
                            if len(hum):
                                st.metric("Labelers agree (F1)", f"{hum.f1.iloc[0]:.2f}",
                                          "human ceiling", delta_color="off", delta_arrow="off",
                                          border=True)

    st.divider()
    batch_view()

with tab_score:
    scores = load_scores()
    if scores is None:
        st.caption("Run python -m src.initiatives.evaluate_mapping to fill this tab.")
    else:
        gold = scores.gold.iloc[0]
        if "provisional" in gold:
            st.warning("**Provisional scores.** The gold labels are still the author's draft; "
                       "they become final once both labelers' answers are in.",
                       icon=":material/pending:")
        elif "labelers" in gold:
            st.info("Scored against **each labeler separately** (Labeler A, Labeler B), then averaged. The "
                    "dashed line is how well the two labelers agree with each other.",
                    icon=":material/group:")
        test = scores[scores.split == "test"]
        best = test[test.method.str.contains("chosen on dev")].iloc[0]
        base = test[test.method.str.startswith("baseline")].iloc[0]
        with st.container(horizontal=True):
            st.metric("Test F1 (our pipeline)", f"{best.micro_f1:.2f}",
                      f"{best.micro_f1 - base.micro_f1:+.2f} vs baseline", border=True)
            st.metric("Precision", f"{best.micro_precision:.2f}", "of predicted tasks, correct",
                      delta_color="off", delta_arrow="off", border=True)
            st.metric("Recall", f"{best.micro_recall:.2f}", "of labeled tasks, found",
                      delta_color="off", delta_arrow="off", border=True)
        st.subheader("Initiative → tasks, 20 held-out test initiatives", anchor=False)
        st.plotly_chart(score_chart(test), width="stretch", config={"displayModeBar": False})
        st.caption("Every method was tuned on the 10 dev initiatives only; the highlighted one "
                   "was chosen on dev before the test set was scored.")
        if SKILL_SCORES():
            sk, hs = SKILL_SCORES()
            st.caption(f"Skills (Vish's affinity table v0, untuned): test F1 {sk:.2f}; the two "
                       f"labelers agree at {hs:.2f}.")
        with st.expander("Table view: dev and test"):
            st.dataframe(scores[["method", "split", "initiatives", "micro_precision",
                                 "micro_recall", "micro_f1", "macro_f1"]]
                         .sort_values(["split", "micro_f1"], ascending=[False, False]),
                         hide_index=True, width="stretch")
        if TOKEN_LOG.exists():
            tl = pd.read_csv(TOKEN_LOG)
            tl = tl[tl.sprint.isin(["sprint5", "sprint6"])]
            if len(tl):
                st.markdown("**LLM use (Sprint 5 evaluation + Sprint 6 live runs; every call "
                            "cached on disk)**")
                st.dataframe(tl.groupby(["sprint", "model"]).agg(
                    Calls=("model", "size"), **{"Input tokens": ("input_tokens", "sum"),
                                                "Output tokens": ("output_tokens", "sum")})
                    .reset_index().rename(columns={"sprint": "Sprint", "model": "Model"}),
                    hide_index=True, width="stretch",
                    column_config={c: st.column_config.NumberColumn(format="localized")
                                   for c in ("Input tokens", "Output tokens")})

st.markdown('<div class="tw-foot">Taxonomy of Work · Section A, Team 2 · data: USAJobs postings, '
            'O*NET 31.0 · LLM: Claude Opus 5.5 (cached)</div>', unsafe_allow_html=True)
