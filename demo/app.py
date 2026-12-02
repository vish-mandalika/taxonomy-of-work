"""Taxonomy of Work demo app (Sprint 5).

  streamlit run demo/app.py          # from the repo root

Tabs:
  1. Explore the taxonomy  - sunburst of the 46 task leaves (L3 > L2 > leaf), filter by job family
  2. Find tasks            - type any work description, get the closest task leaves
  3. Initiatives           - an initiative -> its activities, tasks and skills ("Why this skill?");
                             typed text runs the full pipeline live on request (Sprint 6)
  4. How good is it?       - test scores per method (reports/sprint5_eval_summary.csv), LLM use

Data: demo/data/taxonomy.json (python -m src.demo.export_taxonomy) and data/initiatives/.
Week 2 inputs, shown automatically once the files exist:
  demo/data/initiative_tasks.csv   initiative_id, task_id, score           (python -m src.initiatives.map_tasks)
  demo/data/initiative_activities.csv  the LLM's activities and their matched tasks
  demo/data/task_skill_map.csv     task_id, skill, score, evidence, semantic, cooccurrence,
                                   onet_prior                              (Vish: affinity table)
  Until it exists the skills view uses demo/data/task_skill_map_sample.csv, shown as sample data
  (python -m src.demo.sample_skill_map: meaning similarity only).
"""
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
from src.initiatives.live import OUTSIDE, PARTLY, LiveError, Pipeline  # noqa: E402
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
    d = json.loads((DATA / "taxonomy.json").read_text())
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
    st.markdown(f"#### {leaf['name']}")
    st.caption(f"{leaf['l3_name']}  ›  {leaf['l2_name']}  ›  task {leaf['id']}"
               + ("  ·  provisional (not stable across seeds)" if leaf["provisional"] else ""))
    st.write(leaf["description"])
    a, b, c = st.columns(3)
    a.metric("Task statements", leaf["statements"])
    b.metric("Postings", leaf["postings"])
    c.metric("Agencies", leaf["agencies"])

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


def section_b_view(task_ids, top=8):
    """Section B's skill topics for a set of tasks (meaning similarity, centred per topic)."""
    sb = load_section_b()
    if sb is None:
        return
    hit = sb[sb.task_id.isin(task_ids)]
    if hit.empty:
        return
    agg = (hit.groupby(["sb_name", "sb_l2"])
           .agg(score=("semantic_centred", "sum"), tasks=("task_id", "nunique"),
                similarity=("semantic", "max"), status=("sb_status", "first"))
           .sort_values("score", ascending=False).head(top).reset_index())
    st.markdown("**Skills from Section B's skill taxonomy**")
    st.caption("Section B's 87 skill topics, matched to each task by meaning similarity. "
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


def skills_view(task_ids, top=7):   # top 7, as tuned on dev (src/mapping/tune.py)
    """Skills for a set of tasks: summed affinity, the three signals, and the evidence behind each."""
    st.markdown("**Skills**")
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
    agg = (hit.groupby("skill")
           .agg(score=("score", "sum"), tasks=("task_id", "nunique"),
                **{c: (c, "mean") for c in SIGNALS})
           .sort_values("score", ascending=False).head(top))
    shown = [c for c in SIGNALS if agg[c].notna().any()]
    table = agg.reset_index()[["skill", "score", "tasks"] + shown].rename(
        columns={"skill": "Skill", "score": "Affinity", "tasks": "From tasks", **SIGNALS})
    cfg = {"Affinity": st.column_config.NumberColumn(format="%.2f",
                                                     help="Summed over this initiative's tasks"),
           **{SIGNALS[c]: st.column_config.ProgressColumn(SIGNALS[c], min_value=0.0,
                                                          max_value=1.0, format="%.2f")
              for c in shown}}
    st.dataframe(table, hide_index=True, width="stretch", column_config=cfg)
    missing = [SIGNALS[c] for c in SIGNALS if c not in shown]
    if missing:
        st.caption("Not in this table yet: " + ", ".join(missing) + ".")

    info = leaves.set_index("id")
    st.markdown("**Why this skill?**")
    for skill in agg.index:
        with st.expander(skill):
            for r in hit[hit.skill == skill].sort_values("score", ascending=False).itertuples():
                sig = " · ".join(f"{SIGNALS[c][0].lower() + SIGNALS[c][1:]} {getattr(r, c):.2f}"
                                 for c in SIGNALS if pd.notna(getattr(r, c)))
                st.markdown(f"**{r.task_id} {info.loc[r.task_id, 'name']}**"
                            + (f" <span style='opacity:.65'>({sig})</span>" if sig else ""),
                            unsafe_allow_html=True)
                if isinstance(r.evidence, str) and r.evidence:
                    st.markdown(f"> {r.evidence}")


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
        marker=dict(color=np.where(chosen, L3_COLORS[0], "#a3a39e"), cornerradius=4),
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

st.title("Taxonomy of Work")
st.caption(f"A task taxonomy learned from federal (USAJobs) job postings: "
           f"{d['totals']['statements']:,} task statements from {d['totals']['postings']:,} "
           f"postings, grouped into {len(leaves)} tasks, {len(L2)} groups and {len(L3)} areas.")

# ---------- live pipeline (Sprint 6) ----------

@st.cache_resource(show_spinner="Loading the pipeline…")
def live_pipeline():
    """The same pipeline as python -m src.run; raises LiveError (e.g. no API key)."""
    os.chdir(ROOT)                 # the pipeline reads repo-relative paths
    return Pipeline()


def live_status(res):
    cost = "n/a" if res.cost_usd is None else f"${res.cost_usd:.3f}"
    usage = (f"{res.api_calls} LLM calls ({res.cache_hits} cached) · "
             f"{res.input_tokens + res.output_tokens:,} tokens · {cost} · {res.seconds:.0f}s")
    if res.status == OUTSIDE:
        st.warning("**Outside our taxonomy.** Few or none of this initiative's activities match a "
                   "task learned from federal job postings, so no tasks are claimed. "
                   + usage, icon=":material/block:")
    elif res.status == PARTLY:
        st.info(f"**Partly outside our taxonomy.** {len(res.unmatched)} of "
                f"{res.activities.activity_no.nunique()} activities have no good match "
                "(shown below). " + usage, icon=":material/rule:")
    else:
        st.success("**Full pipeline.** Every activity matched a task. " + usage,
                   icon=":material/check_circle:")


def activities_view(acts, hits):
    """acts: activity rows (activity_no, activity); hits: {activity_no: [task_id, ...]}."""
    info = leaves.set_index("id")
    st.markdown("**Activities the AI found, and the task each one maps to**")
    lines = []
    for no, g in acts.groupby("activity_no"):
        match = "<br>".join(
            f"&emsp;→ **{t} {info.loc[t, 'name']}** "
            f"<span style='opacity:.65'>· {info.loc[t, 'l3_name']} › "
            f"{info.loc[t, 'l2_name']}</span>" for t in hits.get(int(no), [])) \
            or "&emsp;→ <span style='opacity:.65'>no good match in the taxonomy</span>"
        lines.append(f"{no}. {g.activity.iloc[0]}<br>{match}")
    st.markdown("\n".join(lines), unsafe_allow_html=True)


def tasks_view(task_ids, scores):
    info = leaves.set_index("id")
    task_ids = list(task_ids)
    st.markdown("**Tasks for this initiative**")
    if not task_ids:
        st.caption("No tasks: nothing in the taxonomy fits this initiative well enough.")
        return []
    st.dataframe(pd.DataFrame({"Task": task_ids,
                               "Name": info.loc[task_ids].name.values,
                               "Area": info.loc[task_ids].l3_name.values,
                               "Similarity": pd.Series(scores).round(2).values}),
                 hide_index=True, width="stretch", column_config={"Similarity": SIM_COL})
    return task_ids


tab_explore, tab_search, tab_init, tab_score = st.tabs(
    ["Explore the taxonomy", "Find tasks", "Initiatives", "How good is it?"])

with tab_explore:
    family = st.selectbox("Job family", ["All job families"] + d["job_families"])
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.plotly_chart(sunburst(family), width="stretch")
        st.caption("Inner ring: 5 areas. Outer ring: 12 groups. Click a group to see its "
                   "tasks; click the centre to go back. Size = number of task statements.")
    with right:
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
    query = st.text_input("Work description",
                          placeholder="e.g. reconcile the general ledger before the audit")
    if query.strip():
        scores = rank_tasks(query, d["embedding_model"], centroids)
        st.dataframe(task_table(scores), hide_index=True, width="stretch",
                     column_config={"Similarity": SIM_COL})

with tab_init:
    st.markdown("An **initiative** is a business goal. The system breaks it into the tasks "
                "it needs and the skills those tasks require.")
    labels = (inits.initiative_id + "  " + inits.title).tolist()
    by_id = dict(zip(inits.initiative_id, labels))
    picks = [i for i in DEMO_PICKS if i in by_id]
    if picks:
        st.caption("Quick picks")
        for col, i in zip(st.columns(len(picks)), picks):
            if col.button(f"{i} · {DEMO_PICKS[i]}", help=by_id[i], width="stretch"):
                st.session_state["initiative"] = by_id[i]
    choice = st.selectbox("Initiative", labels, index=None, placeholder="Choose an initiative…",
                          key="initiative")
    custom = st.text_area("…or write your own", placeholder="Describe a business goal")
    if choice:
        row = inits.iloc[labels.index(choice)]
        text, iid = row.description, row.initiative_id
        st.info(text)
    elif custom.strip():
        text, iid = custom, None
    else:
        text = iid = None

    if text:
        info = leaves.set_index("id")
        pipeline = optional_csv(INITIATIVE_TASKS, EXTRA_TASKS)
        live_res = st.session_state.get("live", {}).get(text.strip()) if iid is None else None
        if pipeline is not None and iid in set(pipeline.initiative_id):
            got = pipeline[pipeline.initiative_id == iid].sort_values("score", ascending=False)
            acts = optional_csv(INITIATIVE_ACTIVITIES, EXTRA_ACTIVITIES)
            if acts is not None:
                a = acts[acts.initiative_id == iid]
                hits = (a[a.picked] if "picked" in a else a[a["rank"] == 1])
                activities_view(a, {no: list(g.task_id) for no, g in hits.groupby("activity_no")})
            task_ids = tasks_view(got.task_id, got.score)
        elif live_res is not None:
            live_status(live_res)
            activities_view(live_res.activities,
                            {int(n): [t for t, nos in zip(live_res.tasks.task_id,
                                                          live_res.tasks.activities)
                                      if str(n) in nos.split(";")]
                             for n in live_res.activities.activity_no.unique()})
            task_ids = tasks_view(live_res.tasks.task_id, live_res.tasks.score)
        else:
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
            st.markdown("**Tasks (baseline: whole-initiative embedding similarity)**")
            st.caption("Fast, no LLM. Press the button above for the full pipeline "
                       "(activities matched one by one), the method that scored best on test.")
            table = task_table(rank_tasks(text, d["embedding_model"], centroids), top=6)
            st.dataframe(table, hide_index=True, width="stretch",
                         column_config={"Similarity": SIM_COL})
            task_ids = list(table.Task)

        skills_view(task_ids)
        section_b_view(task_ids)

        # The labelers' answers and the per-initiative score; shown once labeling is finished.
        labels = load_labels()
        if iid and len(labels) >= 2 and all(iid in df.index for df in labels.values()):
            info = leaves.set_index("id")
            with st.expander("What the two labelers said, and the score"):
                for name, df in labels.items():
                    r = df.loc[iid]
                    tasks = [t.strip().zfill(3) for t in r.tasks.replace(",", ";").split(";")
                             if t.strip()]
                    st.markdown(f"**{name.replace('_', ' ')}:** " + ", ".join(
                        f"{t} {info.loc[t, 'name']}" if t in info.index else t for t in tasks)
                        + f"  \n<span style='opacity:.7'>Skills: "
                          f"{r.skills.replace(';', ', ')}</span>", unsafe_allow_html=True)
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
                        x, y, z = st.columns(3)
                        x.metric("F1 (pipeline, mean over labelers)", f"{p.f1:.2f}",
                                 f"{p.f1 - q.f1:+.2f} vs baseline")
                        y.metric("Baseline F1", f"{q.f1:.2f}")
                        if len(hum):
                            z.metric("Labelers agree (F1)", f"{hum.f1.iloc[0]:.2f}")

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
        a, b, c = st.columns(3)
        a.metric("Test F1 (our pipeline)", f"{best.micro_f1:.2f}",
                 f"{best.micro_f1 - base.micro_f1:+.2f} vs baseline")
        b.metric("Precision", f"{best.micro_precision:.2f}")
        c.metric("Recall", f"{best.micro_recall:.2f}")
        st.markdown("**Initiative → tasks, 20 held-out test initiatives**")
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
