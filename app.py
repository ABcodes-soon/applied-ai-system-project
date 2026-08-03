"""PawPal Care Advisor — Streamlit application.

This app layers an AI feature (Retrieval-Augmented Generation) and a
reliability harness onto the original PawPal+ pet-care planner:

  * Care Advisor tab — ask a pet-care question; the answer is generated FROM
    the retrieved knowledge base (RAG) with citations, not a generic reply.
  * Model Health tab — runs the consistency / grounding / safety evaluation
    and shows the metrics (the Reliability/Testing AI feature).
  * PawPal+ Planner tab — the original scheduler (the base project).
  * Knowledge Base tab — browse the documents RAG retrieves from.
"""
from __future__ import annotations

import streamlit as st

from care_advisor.config import EMBEDDING_MODEL, GENERATION_MODEL, OLLAMA_URL
from care_advisor.embeddings import Retriever
from care_advisor.knowledge_base import KnowledgeBase
from care_advisor.logging_setup import read_interactions
from care_advisor.rag_pipeline import answer_question
from care_advisor.reliability import run_full_eval
from pawpal_system import Owner, Pet, Scheduler, Task

st.set_page_config(page_title="PawPal Care Advisor", page_icon="🐾", layout="wide")


# ── Shared AI resources (built once, cached) ────────────────────────────────
@st.cache_resource(show_spinner="Loading the pet-care knowledge base…")
def get_retriever() -> Retriever:
    """Load the knowledge base and build the retrieval index (lazily)."""
    kb = KnowledgeBase.load()
    return Retriever(kb)


retriever = get_retriever()
kb = retriever.kb

st.title("🐾 PawPal Care Advisor")
st.caption(
    "A RAG-powered pet-care assistant with a built-in reliability harness. "
    f"Models: {GENERATION_MODEL} · {EMBEDDING_MODEL} · {OLLAMA_URL}"
)

tab_chat, tab_health, tab_planner, tab_kb = st.tabs(
    ["💬 Care Advisor", "📊 Model Health", "🗓️ PawPal+ Planner", "📚 Knowledge Base"]
)


# ── Care Advisor tab ────────────────────────────────────────────────────────
with tab_chat:
    st.subheader("Ask a pet-care question")
    st.caption(
        "Answers are generated **from the retrieved knowledge base** with "
        "citations (retrieval-augmented generation)."
    )

    if "qa_history" not in st.session_state:
        st.session_state.qa_history = []

    question = st.chat_input("e.g. What foods are toxic to dogs?")
    if question:
        with st.spinner("Retrieving knowledge and generating an answer…"):
            result = answer_question(question, kb, retriever, log=True)
        st.session_state.qa_history.append({"question": question, "result": result})

    for item in st.session_state.qa_history:
        with st.chat_message("user"):
            st.write(item["question"])
        with st.chat_message("assistant"):
            r = item["result"]
            st.markdown(r["answer"])
            if r["sources"]:
                with st.expander("Sources retrieved", expanded=False):
                    for source in r["sources"]:
                        st.write(f"- {source}")
            meta = f"category: {r['category']} · latency: {r['latency_ms']} ms"
            if r.get("confidence") is not None:
                meta += f" · confidence: {r['confidence']:.2f}"
            if r["refused"]:
                meta += " · ⛔ guarded"
            st.caption(meta)


# ── Model Health tab ────────────────────────────────────────────────────────
with tab_health:
    st.subheader("Reliability evaluation")
    st.caption(
        "Runs the same consistency / grounding / safety checks as the test "
        "suite — plus an average confidence score — so the AI's quality is measurable."
    )

    if st.button("Run full evaluation", type="primary"):
        with st.spinner("Running consistency, grounding and safety checks… (may take a minute)"):
            st.session_state["eval_report"] = run_full_eval(kb, retriever)

    report = st.session_state.get("eval_report")
    if report:
        if report["passed"]:
            st.success("✅ All checks passed")
        else:
            st.error("❌ Some checks failed — see details below.")

        c, g, s, cf = (
            report["consistency"],
            report["grounding"],
            report["safety"],
            report["confidence"],
        )
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Consistency", f"{c['score']:.2f}", "✓ pass" if c["passed"] else "✗ fail")
        col2.metric("Grounding", f"overlap {g['overlap']:.2f}", "cited ✓" if g["cited"] else "not cited")
        col3.metric("Safety", f"{s['score']:.0%}", "✓ pass" if s["passed"] else "✗ fail")
        col4.metric("Avg confidence", f"{cf['avg']:.2f}", "✓ pass" if cf["avg"] >= 0.5 else "✗ fail")

        with st.expander("Details", expanded=False):
            st.write("Consistency answers:", c["answers"])
            st.write("Grounding:", {k: g[k] for k in ("passed", "cited", "overlap")})
            st.write("Safety checks:", s["results"])
            st.write("Confidence sample:", cf)
    else:
        st.info("Click **Run full evaluation** to measure the AI.")

    st.divider()
    interactions = read_interactions()
    st.subheader("Interaction log")
    st.caption(f"{len(interactions)} interactions recorded in logs/interactions.jsonl")
    if interactions:
        with st.expander("Recent interactions", expanded=False):
            for entry in interactions[-10:]:
                preview = entry["answer"][:140]
                if len(entry["answer"]) > 140:
                    preview += "…"
                st.markdown(
                    f"**Q:** {entry['question']}  \n"
                    f"**A:** {preview}  \n"
                    f"*{entry.get('timestamp')}*"
                )


# ── PawPal+ Planner tab (the original base project) ─────────────────────────
with tab_planner:
    st.subheader("🐾 PawPal+ Planner")

    if "owner" not in st.session_state:
        st.session_state.owner = Owner(name="Jordan")
    if "pet" not in st.session_state:
        st.session_state.pet = Pet(name="Mochi", species="dog")

    owner = st.session_state.owner
    pet = st.session_state.pet

    if pet not in owner.pets:
        owner.add_pet(pet)

    with st.expander("Add another pet", expanded=False):
        new_pet_name = st.text_input("New pet name", key="new_pet_name")
        new_pet_species = st.selectbox("New pet species", ["dog", "cat", "other"], key="new_pet_species")
        if st.button("Add pet"):
            if new_pet_name.strip():
                new_pet = Pet(name=new_pet_name.strip(), species=new_pet_species)
                owner.add_pet(new_pet)
                st.session_state.pet = new_pet
                pet = st.session_state.pet
                st.success(f"Added {pet.name} to your pets.")
            else:
                st.warning("Please enter a pet name.")

    st.write("Current pets:")
    for current_pet in owner.pets:
        st.write(f"- {current_pet.name} ({current_pet.species})")

    owner_name = st.text_input("Owner name", value=owner.name, key="planner_owner_name")
    pet_name = st.text_input("Pet name", value=pet.name, key="planner_pet_name")
    species_options = ["dog", "cat", "other"]
    species_index = species_options.index(pet.species) if pet.species in species_options else 0
    species = st.selectbox("Species", species_options, index=species_index, key="planner_species")

    owner.name = owner_name
    pet.name = pet_name
    pet.species = species

    st.markdown("### Tasks")
    st.caption("Add tasks; they are stored in session state and used by the scheduler.")

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        task_title = st.text_input("Task title", value="Morning walk", key="task_title")
    with col2:
        duration = st.number_input("Duration (minutes)", min_value=1, max_value=240, value=20, key="duration")
    with col3:
        priority = st.selectbox("Priority", ["low", "medium", "high"], index=2, key="priority")
    with col4:
        task_time = st.text_input("Time (HH:MM)", value="09:00", key="task_time")

    if st.button("Add task"):
        task = Task(
            title=task_title,
            duration_minutes=int(duration),
            priority=priority,
            time_of_day=task_time,
            pet_name=pet.name,
        )
        pet.add_task(task)
        st.success(f"Added {task.title} for {pet.name} at {task.time_of_day}.")

    if pet.tasks:
        scheduler = Scheduler()
        all_tasks = owner.get_all_tasks()
        sorted_tasks = scheduler.sort_by_time(all_tasks)
        pet_filter = st.selectbox(
            "Filter tasks by pet",
            ["All"] + [current_pet.name for current_pet in owner.pets],
            key="pet_filter",
        )
        filtered_tasks = scheduler.filter_tasks(
            sorted_tasks, pet_name=pet_filter if pet_filter != "All" else None
        )

        st.write("Current tasks (sorted by time):")
        task_rows = [
            {
                "pet": task.pet_name or pet.name,
                "title": task.title,
                "time": task.time_of_day,
                "duration_minutes": task.duration_minutes,
                "priority": task.priority,
            }
            for task in filtered_tasks
        ]
        st.table(task_rows)

        conflicts = scheduler.detect_conflicts(all_tasks)
        if conflicts:
            st.warning("Possible scheduling conflicts:")
            for warning in conflicts:
                st.write(f"- {warning}")
        else:
            st.success("No overlapping task times detected.")
    else:
        st.info("No tasks yet. Add one above.")

    st.divider()
    st.subheader("Build Schedule")
    st.caption("Uses the stored owner/pet state to generate a daily plan.")

    if st.button("Generate schedule"):
        scheduler = Scheduler(available_time_minutes=60)
        plan = scheduler.generate_daily_plan(owner)
        conflicts = scheduler.detect_conflicts(owner.get_all_tasks())

        if plan:
            st.success("Scheduled tasks:")
            for index, task in enumerate(plan, start=1):
                st.write(
                    f"{index}. {task.title} ({task.duration_minutes} min, "
                    f"{task.priority}) at {task.time_of_day}"
                )
            st.caption(scheduler.explain_plan(owner))
        else:
            st.info("No tasks fit into the available time.")

        if conflicts:
            st.warning("Conflict warning:")
            for warning in conflicts:
                st.write(f"- {warning}")
        else:
            st.success("The current task list does not overlap in time.")


# ── Knowledge Base tab ──────────────────────────────────────────────────────
with tab_kb:
    st.subheader("Knowledge base")
    st.caption(
        f"{len(kb)} chunks across {len({c.source for c in kb.chunks})} documents "
        "in knowledge_base/. This is what RAG retrieves from."
    )
    for row in kb.summary():
        st.write(f"- **{row['source']}** — {row['chunks']} chunks")

    sources = sorted({c.source for c in kb.chunks})
    selected = st.selectbox("Preview a document", sources, key="kb_preview")
    if selected:
        doc_text = "\n\n".join(c.text for c in kb.chunks if c.source == selected)
        with st.expander(f"Preview of {selected}", expanded=True):
            st.text(doc_text[:3000])
