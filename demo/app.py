"""Taxonomy of Work demo app (Sprint 5).

  streamlit run demo/app.py          # from the repo root

Tabs:
  1. Explore the taxonomy  - sunburst of the 46 task leaves (L3 > L2 > leaf), filter by job family
  2. Find tasks            - type any work description, get the closest task leaves
  3. Initiatives           - an initiative -> its tasks (and skills once the mapping table exists)

Data: demo/data/taxonomy.json (python -m src.demo.export_taxonomy) and data/initiatives/.
Week 2 inputs, shown automatically once the files exist:
  demo/data/initiative_tasks.csv   initiative_id, task_id, score           (python -m src.initiatives.map_tasks)
  demo/data/initiative_activities.csv  the LLM's activities and their matched tasks
  demo/data/task_skill_map.csv     task_id, skill, score, evidence         (Vish: affinity table)
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "demo/data"
INIT_DIR = ROOT / "data/initiatives"
INITIATIVE_TASKS = DATA / "initiative_tasks.csv"
INITIATIVE_ACTIVITIES = DATA / "initiative_activities.csv"
TASK_SKILL_MAP = DATA / "task_skill_map.csv"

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
    key_path = INIT_DIR / "author_key.csv"
    key = pd.read_csv(key_path, dtype=str).fillna("") if key_path.exists() else None
    return inits, key


@st.cache_resource(show_spinner="Loading the embedding model…")
def load_model(name):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(name)


def rank_tasks(text, model_name, centroids):
    v = load_model(model_name).encode([text], normalize_embeddings=True)[0]
    return centroids @ v


def optional_csv(path):
    return pd.read_csv(path, dtype={"task_id": str, "initiative_id": str}) if path.exists() else None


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
    for ex in leaf["examples"][:5]:
        st.markdown(f"- {ex}")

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


# ---------- page ----------

st.title("Taxonomy of Work")
st.caption(f"A task taxonomy learned from federal (USAJobs) job postings: "
           f"{d['totals']['statements']:,} task statements from {d['totals']['postings']:,} "
           f"postings, grouped into {len(leaves)} tasks, {len(L2)} groups and {len(L3)} areas.")

tab_explore, tab_search, tab_init = st.tabs(["Explore the taxonomy", "Find tasks", "Initiatives"])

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
    choice = st.selectbox("Initiative", labels, index=None, placeholder="Choose an initiative…")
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
        pipeline = optional_csv(INITIATIVE_TASKS)
        task_skill = optional_csv(TASK_SKILL_MAP)
        if pipeline is not None and iid in set(pipeline.initiative_id):
            got = pipeline[pipeline.initiative_id == iid].sort_values("score", ascending=False)
            info = leaves.set_index("id")
            acts = optional_csv(INITIATIVE_ACTIVITIES)
            if acts is not None:
                a = acts[acts.initiative_id == iid]
                a = a[a.picked] if "picked" in a else a[a["rank"] == 1]
                st.markdown("**Activities the AI found, and the task each one maps to**")
                lines = []
                for no, g in acts[acts.initiative_id == iid].groupby("activity_no"):
                    hit = a[a.activity_no == no]
                    match = "<br>".join(
                        f"&emsp;→ **{t} {info.loc[t, 'name']}** "
                        f"<span style='opacity:.65'>· {info.loc[t, 'l3_name']} › "
                        f"{info.loc[t, 'l2_name']}</span>" for t in hit.task_id) \
                        or "&emsp;→ <span style='opacity:.65'>no good match in the taxonomy</span>"
                    lines.append(f"{no}. {g.activity.iloc[0]}<br>{match}")
                st.markdown("\n".join(lines), unsafe_allow_html=True)
            st.markdown("**Tasks for this initiative**")
            st.dataframe(pd.DataFrame({"Task": got.task_id.values,
                                       "Name": info.loc[got.task_id].name.values,
                                       "Area": info.loc[got.task_id].l3_name.values,
                                       "Similarity": got.score.round(2).values}),
                         hide_index=True, width="stretch", column_config={"Similarity": SIM_COL})
            task_ids = list(got.task_id)
        else:
            st.markdown("**Tasks (baseline: whole-initiative embedding similarity)**")
            st.caption("Custom text uses the fast baseline. The 30 gold-set initiatives use "
                       "the full pipeline (activities matched one by one).")
            table = task_table(rank_tasks(text, d["embedding_model"], centroids), top=6)
            st.dataframe(table, hide_index=True, width="stretch",
                         column_config={"Similarity": SIM_COL})
            task_ids = list(table.Task)

        st.markdown("**Skills**")
        if task_skill is None:
            st.caption("Skills appear here once the task–skill mapping table "
                       "(demo/data/task_skill_map.csv) is in place.")
        else:
            sk = (task_skill[task_skill.task_id.isin(task_ids)]
                  .groupby("skill").score.sum().sort_values(ascending=False).head(8))
            st.dataframe(sk.rename("Affinity").reset_index(), hide_index=True, width="stretch")

        if iid and author_key is not None:
            k = author_key.set_index("initiative_id").loc[iid]
            with st.expander("Expected answer (gold set draft)"):
                exp = k.expected_tasks.split(";")
                st.markdown("**Tasks:** " + ", ".join(
                    f"{t} {leaves.set_index('id').loc[t, 'name']}" for t in exp))
                st.markdown("**Skills:** " + k.expected_skills.replace(";", ", "))
                if k.author_note:
                    st.caption(k.author_note)
