from pathlib import Path

from app.graph.workflow import get_customer_graph


def main():

    graph = get_customer_graph()

    output_dir = Path("docs")

    output_dir.mkdir(parents=True, exist_ok=True)

    drawable_graph = graph.get_graph()

    # ======================================
    # MERMAID SOURCE
    # ======================================

    mermaid = drawable_graph.draw_mermaid()

    mermaid_path = output_dir / "customer_workflow.mmd"

    mermaid_path.write_text(mermaid, encoding="utf-8")

    print(f"Mermaid saved: {mermaid_path}")

    # ======================================
    # MARKDOWN DOCUMENTATION
    # ======================================

    markdown_path = output_dir / "customer_workflow.md"

    markdown_path.write_text(
        "# Shramii Customer Workflow\n\n" "```mermaid\n" + mermaid + "\n```\n",
        encoding="utf-8",
    )

    print(f"Markdown saved: {markdown_path}")

    # ======================================
    # PNG VISUALIZATION
    # ======================================

    try:

        png = drawable_graph.draw_mermaid_png()

        png_path = output_dir / "customer_workflow.png"

        png_path.write_bytes(png)

        print(f"PNG saved: {png_path}")

    except Exception as exc:

        print("PNG generation unavailable: " f"{type(exc).__name__}")

        print("Mermaid and Markdown files remain available.")


if __name__ == "__main__":

    main()
