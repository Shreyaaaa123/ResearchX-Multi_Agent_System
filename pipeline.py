
from agents import (
    build_reader_agent,
    build_search_agent,
    writer_chain,
    critic_chain
)


def run_research_pipeline(topic: str) -> dict:

    state = {}

    try:
        # STEP 1 - Search Agent
        print("\n" + "=" * 50)
        print("STEP 1: SEARCH AGENT")
        print("=" * 50)

        search_agent = build_search_agent()

        search_result = search_agent.invoke({
            "messages": [
                ("user", f"Find recent, reliable and detailed information about: {topic}")
            ]
        })

        state["search_results"] = search_result["messages"][-1].content

        print("\nSearch Results:\n", state["search_results"])

        # STEP 2 - Reader Agent
        print("\n" + "=" * 50)
        print("STEP 2: READER AGENT")
        print("=" * 50)

        reader_agent = build_reader_agent()

        reader_result = reader_agent.invoke({
            "messages": [
                ("user",
                 f"Based on the following search results about '{topic}', "
                 f"pick the most relevant URL and scrape it for deeper content.\n\n"
                 f"Search Results:\n{state['search_results'][:800]}")
            ]
        })

        state["scraped_content"] = reader_result["messages"][-1].content

        print("\nScraped Content:\n", state["scraped_content"])

        # STEP 3 - Writer Chain
        print("\n" + "=" * 50)
        print("STEP 3: WRITER AGENT")
        print("=" * 50)

        research_combined = (
            f"SEARCH RESULTS:\n{state['search_results']}\n\n"
            f"DETAILED SCRAPED CONTENT:\n{state['scraped_content']}"
        )

        state["report"] = writer_chain.invoke({
            "topic": topic,
            "research": research_combined
        })

        print("\nFinal Research Report:\n", state["report"])

        # STEP 4 - Critic Chain
        print("\n" + "=" * 50)
        print("STEP 4: CRITIC AGENT")
        print("=" * 50)

        state["feedback"] = critic_chain.invoke({
            "report": state["report"]
        })

        print("\nCritic Feedback:\n", state["feedback"])

        print("\n" + "=" * 50)
        print("RESEARCH PIPELINE COMPLETED SUCCESSFULLY!")
        print("=" * 50)

        return state

    except Exception as e:
        print("\nERROR IN RESEARCH PIPELINE:", str(e))
        state["error"] = str(e)
        return state


if __name__ == "__main__":

    topic = input("\nEnter a research topic: ")

    result = run_research_pipeline(topic)

