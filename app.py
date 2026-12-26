"""ResearchX: Streamlit UI for the multi-agent research pipeline.

Keep this file next to pipeline.py and agents.py, then run:
    streamlit run app.py
"""

import re
import sys
import threading

import streamlit as st

STEPS = [
    "Searching the web",
    "Reading the best source",
    "Writing the report",
    "Reviewing the report",
]


class StepTracker:
    """Passes printed text to the terminal and spots pipeline.py's "STEP n" lines.

    This gives live progress without any change to pipeline.py. Each visitor's
    run has its own thread, so callbacks are kept per thread and people can use
    the app at the same time without seeing each other's progress.
    """

    def __init__(self, terminal):
        self.terminal = terminal
        self.local = threading.local()

    def set_callback(self, on_step):
        self.local.on_step = on_step

    def write(self, text):
        on_step = getattr(self.local, "on_step", None)
        match = re.match(r"\s*STEP (\d+):", text) if on_step else None
        if match:
            on_step(int(match.group(1)))
        try:
            self.terminal.write(text)
        except UnicodeEncodeError:  # some Windows terminals can't print emoji
            self.terminal.write(text.encode("ascii", "replace").decode())
        return len(text)

    def flush(self):
        self.terminal.flush()

    def __getattr__(self, name):
        return getattr(self.__dict__["terminal"], name)


@st.cache_resource
def get_step_tracker():
    """Install the tracker once for the whole app."""
    sys.stdout = StepTracker(sys.stdout)
    return sys.stdout


def to_text(value) -> str:
    """Model output can be a string, a message, or a list of content blocks."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if hasattr(value, "content"):
        return to_text(value.content)
    if isinstance(value, dict):
        return to_text(value.get("text"))
    if isinstance(value, (list, tuple)):
        return "\n".join(filter(None, (to_text(item) for item in value)))
    return str(value)


def show_markdown(text: str):
    # Escape $ so that prices are not rendered as math formulas.
    st.markdown(text.replace("$", r"\$"))


def run_with_progress(topic: str) -> dict:
    """Run the pipeline and show each step as it starts and finishes."""
    with st.status("Starting...", expanded=True) as status:
        lines = [st.empty() for _ in STEPS]
        current = 0

        def draw(active, failed=False):
            for number, (line, name) in enumerate(zip(lines, STEPS), start=1):
                if number < active:
                    line.markdown(f":green[:material/check_circle:] {name}")
                elif number == active and failed:
                    line.markdown(f":red[:material/error:] {name}")
                elif number == active:
                    line.markdown(f":blue[:material/pending:] **{name}**")
                else:
                    line.markdown(f":gray[:material/circle: {name}]")

        def on_step(number):
            nonlocal current
            if number != current + 1 or number > len(STEPS):
                return  # not one of the pipeline's own headings
            current = number
            draw(number)
            status.update(
                label=f"Step {number} of {len(STEPS)}: {STEPS[number - 1]}",
                expanded=True,
            )

        draw(0)
        tracker = get_step_tracker()
        tracker.set_callback(on_step)
        try:
            # Imported here so that a missing API key or package shows up in
            # the page instead of stopping the whole app.
            from pipeline import run_research_pipeline

            result = run_research_pipeline(topic)
        except Exception as error:
            result = {"error": f"{type(error).__name__}: {error}"}
        finally:
            tracker.set_callback(None)

        if result.get("error"):
            draw(current, failed=True)
            status.update(label="Research stopped", state="error", expanded=True)
        else:
            draw(len(STEPS) + 1)
            status.update(label="Research complete", state="complete", expanded=False)

    return {
        "topic": topic,
        "error": result.get("error"),
        "report": to_text(result.get("report")),
        "feedback": to_text(result.get("feedback")),
        "search_results": to_text(result.get("search_results")),
        "scraped_content": to_text(result.get("scraped_content")),
    }


def show_result(run: dict):
    st.subheader(run["topic"].replace("$", r"\$"))

    if run["error"]:
        st.error(f"The pipeline stopped with an error:\n\n{run['error']}")

    sections = [
        ("Report", "report"),
        ("Critic feedback", "feedback"),
        ("Search results", "search_results"),
        ("Scraped content", "scraped_content"),
    ]
    # After an error, show whatever the earlier steps managed to produce.
    sections = [(label, key) for label, key in sections if run[key]]
    if not sections:
        return

    for tab, (_, key) in zip(st.tabs([label for label, _ in sections]), sections):
        with tab:
            if key == "report":
                slug = re.sub(r"[^\w]+", "-", run["topic"]).strip("-")[:50]
                st.download_button(
                    "Download report",
                    data=run["report"],
                    file_name=f"ResearchX-{slug or 'report'}.md",
                    mime="text/markdown",
                    icon=":material/download:",
                    on_click="ignore",
                )
            show_markdown(run[key])


st.set_page_config(page_title="ResearchX", page_icon=":material/search:")

if "runs" not in st.session_state:
    st.session_state.runs = []
    st.session_state.selected = None

st.title("ResearchX")
st.write("Enter a topic. Four agents search, read, write and review a report on it.")

with st.form("research"):
    topic_input = st.text_input(
        "Research topic",
        placeholder="e.g. Solid-state batteries in electric cars",
        max_chars=300,
    )
    submitted = st.form_submit_button("Start research", type="primary")

topic = topic_input.strip()
running = submitted and bool(topic)
if submitted and not topic:
    st.warning("Enter a topic first.")

with st.sidebar:
    st.header("History")
    if not st.session_state.runs:
        st.caption("Your research from this session will appear here.")
    for index in reversed(range(len(st.session_state.runs))):
        past = st.session_state.runs[index]
        if st.button(
            past["topic"],
            key=f"run_{index}",
            icon=":material/error:" if past["error"] else ":material/description:",
            width="stretch",
            disabled=running,  # a click would cancel the research in progress
        ):
            st.session_state.selected = index

if running:
    st.session_state.runs.append(run_with_progress(topic))
    st.session_state.selected = len(st.session_state.runs) - 1
    st.rerun()  # redraw with the history buttons enabled again

if st.session_state.selected is not None:
    show_result(st.session_state.runs[st.session_state.selected])