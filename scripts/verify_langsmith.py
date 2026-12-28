import os
import sys

from dotenv import load_dotenv
from langsmith import Client

load_dotenv()


def main():

    print("=" * 60)
    print("SHRAMII LANGSMITH VERIFICATION")
    print("=" * 60)

    tracing_enabled = os.getenv("LANGSMITH_TRACING", "").lower() == "true"

    api_key = os.getenv("LANGSMITH_API_KEY")

    project_name = os.getenv("LANGSMITH_PROJECT", "shramii-voice-agent")

    endpoint = os.getenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com")

    print("\n=== CONFIGURATION ===")

    print(f"Tracing enabled : {tracing_enabled}")
    print(f"API key present : {bool(api_key)}")
    print(f"Project         : {project_name}")
    print(f"Endpoint        : {endpoint}")

    if not tracing_enabled:

        raise RuntimeError("LangSmith tracing is disabled")

    if not api_key:

        raise RuntimeError("LANGSMITH_API_KEY is missing")

    client = Client()

    print("\n=== PROJECT VERIFICATION ===")

    project = client.read_project(project_name=project_name)

    print(f"Project name : {project.name}")
    print(f"Project ID   : {project.id}")

    print("\n=== RECENT ROOT TRACES ===")

    runs = list(client.list_runs(project_name=project_name, is_root=True, limit=20))

    successful = 0
    failed = 0
    incomplete = 0

    for index, run in enumerate(runs, start=1):

        if run.error:

            status = "FAILED"
            failed += 1

        elif run.end_time is None:

            status = "INCOMPLETE"
            incomplete += 1

        else:

            status = "SUCCESS"
            successful += 1

        duration = "N/A"

        if run.start_time and run.end_time:

            seconds = (run.end_time - run.start_time).total_seconds()

            duration = f"{seconds:.2f}s"

        print(f"\nTrace {index}")
        print(f"Name     : {run.name}")
        print(f"Run ID   : {run.id}")
        print(f"Type     : {run.run_type}")
        print(f"Status   : {status}")
        print(f"Duration : {duration}")

        if run.error:

            print(f"Error    : {str(run.error)[:200]}")

    print("\n" + "=" * 60)
    print("LANGSMITH VERIFICATION SUMMARY")
    print("=" * 60)

    print(f"Project connected : Yes")
    print(f"Traces retrieved  : {len(runs)}")
    print(f"Successful traces : {successful}")
    print(f"Failed traces     : {failed}")
    print(f"Incomplete traces : {incomplete}")

    print("=" * 60)

    if not runs:

        raise RuntimeError("No traces found in LangSmith project")


if __name__ == "__main__":

    try:

        main()

    except Exception as exc:

        print(f"\n[ERROR] {exc}")

        sys.exit(1)

    sys.exit(0)
